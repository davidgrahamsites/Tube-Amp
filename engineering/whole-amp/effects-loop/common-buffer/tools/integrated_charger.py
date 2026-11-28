"""CB-037. Combine the vendor LT1763 model and the loaded, single-survivor mixer fault."""
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from charge_ready import gain, measure, DIODE_SHA, MODEL_SHA
from regulator_bank import EXE, LIB_SHA


class DeckReady(Exception):
    pass


def signal(sic, diode, temp, cap, sign, phase, charger_pf=(10,10)):
    decks=[]
    def capture(deck):
        decks.append(deck)
        raise DeckReady()
    try:
        with patch.object(gain,'_load',capture):
            measure((sic,diode,'finite',temp,cap,4841,(sign,phase)),top_ohm=40400,finite_start=1.94,charger_pf=charger_pf)
    except DeckReady:
        pass
    assert len(decks)==1
    # Restore LTspice function names and put the Rd temperature coefficients on the
    # resistor instance. Both SiC channels use the same conversion.
    net=decks[0].replace('ternary_fcn(','if(').replace('ln(cosh','log(cosh')
    assert net.count('Rd d di Rtemp {50m/(a)}')==2
    net=net.replace('Rd d di Rtemp {50m/(a)}','Rd d di {50m/(a)} tc=2.112e-3,3.6244e-5')
    return net.replace('.MODEL Rtemp RES (TC1=2.112e-3, TC2=3.6244e-5)','* Rd temperature law on part')


def regulator(net, model, mode, phase):
    # The manufacturer macro contains internal absolute node-zero references. A
    # differential port copies terminal voltage in and returns only net pin current.
    offset=(4+phase/360)/20000
    fault=offset-4e-6
    source='0' if mode=='depleted' else f'PWL(0 2.9 {fault:.14g} 2.9 {fault+50e-9:.14g} 0)'
    older='Bcharge19 charger19 top19 I=v(charger19,top19)*(1e-10+2*v(ready19))'
    assert net.count(older)==1
    precharge=older if mode=='depleted' else '* fully charged by regulator'
    return net.replace(older,precharge+f'''
.lib "{model}"
Vsource37 feed37 0 {source}
Rwire37 feed37 wire37 .05
Lwire37 wire37 src37 50n
Blim37 src37 pin37 I=min(.19455,v(src37,pin37)/.15)
Rcin37 pin37 cap37 .05
Cin37 cap37 0 1u
Xreg37 reg37 fb37 0 bypass37 pin37 0 0 pin37 LT1763
Rbyp37 bypass37 0 1G
Rupper37 reg37 fb37 856
Rlower37 fb37 0 1180
Ecopy37 bankimage37 0 top19 rail18 1
Vport37 reg37 bankimage37 0
Freturn37 rail18 top19 Vport37 1
Rother37 top19 rail18 2075
Cpad37 top19 rail18 100p''')


def raw_values(raw):
    header,data=raw.split('Binary:\n'.encode('utf-16le'),1)
    info=header.decode('utf-16le')
    names=re.findall(r'^\s*\d+\s+(\S+)\s+\S+\s*$',info.split('Variables:',1)[1],re.M)
    assert [n.lower() for n in names]==['time','v(mix)','v(top19)','v(rail18)'],names
    dtype=np.dtype([('t','<f8'),('mix','<f4'),('top','<f4'),('ref','<f4')])
    arr=np.frombuffer(data,dtype=dtype)
    assert len(arr)==int(re.search(r'No. Points:\s*(\d+)',info)[1])
    return arr


def simulate(case,model):
    mode,temp,cap,sign,phase,net=case
    onset=(4+phase/360)/20000+.5e-6
    stop=onset+.003013
    if mode!='control':
        net=regulator(net,model,mode,phase)
    net=net.rsplit('.end',1)[0]+f'''.options plotwinsize=0
.tran 0 {stop:.14g} 0 10n
.save V(mix) V(top19) V(rail18)
.end
'''
    with TemporaryDirectory(prefix='renegade-mixer-') as td:
        path=Path(td)/'mixer.cir'
        path.write_text(net)
        run=subprocess.run([EXE,'-b',str(path)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
        log=path.with_suffix('.log').read_bytes().decode('utf-16le')
        if run.returncode or 'Fatal Error' in log or 'Timestep too small' in log:
            raise RuntimeError((case[:5],log[-1500:]))
        arr=raw_values(path.with_suffix('.raw').read_bytes())
    t=abs(arr['t'])
    assert abs(t[-1]-stop)<1e-12 and np.all(np.diff(t)>=0) and np.isfinite(arr['mix']).all()
    ready=arr['top'].astype(float)-arr['ref']
    residual=max(abs(arr['mix'][t>=onset+100e-9]))
    return dict(mode=mode,temp_C=temp,cap_pF=cap,sign=sign,phase_deg=phase,
                residual_V=float(residual),bank_initial_V=ready[0],bank_before_fault_V=np.interp(onset-1e-6,t,ready),
                bank_end_V=ready[-1],completed_s=t[-1],passed=bool(residual<=1),
                deck_sha256=sha256(net.encode()).hexdigest())


def main(sic, diode, model):
    assert sha256(Path(model).read_bytes()).hexdigest()==LIB_SHA
    work=[]
    for temp,cap,sign,phase in product((-25,85),(552.7,567.3),(-1,1),(90,270)):
        net=signal(sic,diode,temp,cap,sign,phase)
        work.extend((mode,temp,cap,sign,phase,net) for mode in ('control','full','depleted'))
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(partial(simulate,model=model),work))
    ref=json.loads((gain.MODULE/'results/ready-margin.json').read_text())['rows']
    for r in rows:
        if r['mode']=='control':
            prev=next(x for x in ref if x['fixture']=='finite' and x['forced_temp_C']==r['temp_C']
                      and (x['terminal_pF'],x['sign'],x['phase_deg'])==(r['cap_pF'],r['sign'],r['phase_deg']))
            r['prior_ngspice_V']=prev['mixer_residual_V']
    out=dict(sic_sha256=MODEL_SHA,diode_sha256=DIODE_SHA,regulator_sha256=LIB_SHA,rows=rows)
    (gain.MODULE/'results/integrated-charger.json').write_text(json.dumps(out,indent=1,default=float)+'\n')


if __name__=='__main__':
    main(*sys.argv[1:4])
