"""CB-085. Simulate the physical raw-sense position, precharge bypass and a cold output short."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import re
import subprocess

from output_thermal_budget import RESULTS, read
from regulator_bank import EXE
from precharge_stress import CAP_F, startup, rail


def simulate(spec):
    raw, pre, limit_mA, state = spec
    limit=limit_mA/1000
    fault=state!='startup'
    fixed=855 if fault else 945
    resistor=pre*(.93 if fault else 1.07)
    drops=0 if fault else 5
    switch_R=0.001 if fault else 3
    bypass='Rclosed before after .001' if state=='welded' else 'Sbp before after ctl 0 bypass'
    driver=('Vfail gate 0 PWL(0 1 1 1 1.000001 0)' if fault else 'Vfail gate 0 1')
    slope=rail.bleed_mA(rail.CAND,1)/1000+1/(324490*.999)-1/330490+1/940000
    # The surviving pass is a current/compliance envelope; the guard-bypass case removes both limits.
    preterm='0' if state=='welded' else f'if(V(closed)>.5,0,{resistor})'
    available=f'max(0,(V(raw)-{drops}-V(pin)-5.5)/({fixed}+{switch_R}+.002+{preterm}))'
    pass_card=('Rfailed after pin .001' if state=='unlimited' else
               f'Bpass after pin I=V(gate)*min({limit},min({available},max(0,(310-V(pin))*5)))')
    load='Rf pin 0 .001' if fault else f'Bload pin 0 I=(.0025+V(pin)*{slope})*limit(V(pin)*1000,0,1)'
    stop=1.01 if fault else 5.
    task=f"""Four-film startup; raw-sense and actuator envelope
Vraw raw 0 {raw}
Vdrop raw driv {drops}
Vone one 0 1
Sstate one closed ctl 0 bypass
Rstate closed 0 100k
Rfloat after pin 1G
Smain driv launch gate 0 safety
.model safety SW(Ron=.001 Roff=1e10 Vt=.5 Vh=0)
Rfeed launch branch {fixed}
Rled branch before {switch_R}
Rpre before after {resistor}
Brawsense ctl 0 V=V(pin)-V(raw)
.model bypass SW(Ron=.001 Roff=1e10 Vt=-145 Vh=10)
{bypass}
{driver}
{pass_card}
{load}
Cbank pin 0 {CAP_F} IC=0
.options method=gear
.tran 0 {stop} 0 50u uic
.meas tran respeak MAX ((V(before)-V(after))**2/{resistor})
.meas tran resvolt MAX V(before,after)
.meas tran peakds MAX V(after,pin)
.meas tran peakpin MAX V(pin)
.meas tran endpin FIND V(pin) AT={stop}
"""
    if not fault:
        task+='.meas tran t60 WHEN V(pin)=60 RISE=1\n.meas tran t300 WHEN V(pin)=300 RISE=1\n'
    if state!='unlimited':
        task+='.meas tran passpeak MAX (V(after,pin)*I(Bpass))\n'
    with TemporaryDirectory(prefix='renegade-precharge-') as td:
        p=Path(td)/'pre.cir';p.write_text(task+'.end\n')
        engine=subprocess.run([EXE,'-b',str(p)],capture_output=True,timeout=60)
        log=p.with_suffix('.log').read_bytes().decode('utf-16le')
        if engine.returncode:
            raise RuntimeError(log[-2200:])
        def measure(name):
            line=next((s for s in log.splitlines() if s.startswith(name+':')),None)
            if not line: raise RuntimeError(log[-1800:])
            if name in ('t60','t300'):
                found=re.search(r'(?i)\bat\s*(?:=\s*)?([-+.\deE]+)',line)
                if not found: raise RuntimeError(line)
                return float(found[1])
            return float(re.search(r'=\s*([-+.\deE]+)',line)[1])
        result={k:measure(k) for k in ('respeak','resvolt','peakds','peakpin','endpin')}
        if not fault:
            result.update(t60=measure('t60'),t300=measure('t300'),
                          reference_s=startup(raw,pre,limit,135,1.07)['time_300_s'])
        if state!='unlimited':
            result['passpeak']=measure('passpeak')
    return dict(raw_V=raw,nominal_precharge_ohm=pre,limit_mA=limit_mA,state=state,**result)


if __name__=='__main__':
    imax=max(read('guarded-cutoff')['limit_range_mA'])
    work=[(v,r,26.73,'startup') for v,r in product((340,390,435,440,550),(6800,8200))]
    work.extend((v,6800,i,mode) for v,i,mode in product((340,440,550),(26.73,imax),('short','welded')))
    work.extend((v,6800,0,'unlimited') for v in (340,440,550))
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(simulate,work))
    (RESULTS/'precharge-faults.json').write_text(json.dumps(dict(rows=rows),indent=1)+'\n')
