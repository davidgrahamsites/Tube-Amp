"""CB-034. Exercise the installed LT1763 manufacturer macromodel in LTspice."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

MODULE = Path(__file__).resolve().parents[1]
LIB_SHA = '057716ae58582f8f8da31f671668bd7da15fdfab16b40c04abbe0c60f73fec2e'
RECT_SHA = '18a58e53f53348a8c5a106d6441a658860700617c23583f0567a5e01a50b8d33'
EXE = '/Applications/LTspice.app/Contents/MacOS/LTspice'
NUMBER = r'[-+]?[0-9]*\.?[0-9]+(?:e[-+]?[0-9]+)?'


def deck(model_path, rectifier, spec):
    mode, temp, supply, fraction, limit = spec
    startup = mode=='startup'
    raw = (f'PWL(0 0 1m {supply})' if startup else
           f'PWL(0 {supply} 1m {supply} 1.00005m 0)')
    # Reverse conduction of the upstream current limiter remains enabled after input loss.
    # The regulator input capacitor and the regulator output get separate current probes.
    gate = {'startup':'1','mute':'1','play':'0','handover':'PWL(0 0 1.080m 0 1.08004m 1)'}[mode]
    metrics = ('.meas tran ready WHEN V(bank)=2.040439 RISE=1\n.meas tran endv FIND V(bank) AT=180m'
               if startup else '''.meas tran before FIND V(bank) AT=.99m
.meas tran at80 FIND V(bank) AT=1.07999m
.meas tran at3 FIND V(bank) AT=4.013m
.meas tran outreverse MAX max(0,-I(Vout)) FROM=1m TO=4.013m
.meas tran qreverse INTEG max(0,-I(Vout)) FROM=1m TO=4.013m
.meas tran feedreverse MAX I(Vfeed) FROM=1m TO=4.013m
.meas tran minbank MIN V(bank) FROM=1m TO=4.013m
.meas tran trip WHEN V(bank)=1.946347 FALL=1
.meas tran floor WHEN V(bank)=1.940 FALL=1''')
    return f"""LT1763 floating charger, {mode}
.lib "{model_path}"
Vfeed feed 0 {raw}
Rwire feed wire .05
Lwire wire src 50n
Blim src pin I=min({limit},v(src,pin)/.15)
Rcin pin capin .05
Cin capin 0 1u
Xreg out fb 0 bypass pin 0 0 pin LT1763
Runused bypass 0 1G
Vout out bank 0
Rupper bank fb 856
Rlower fb 0 1180
Rready bank 0 50400
Rother bank 0 2075
Cpad bank 0 100p
Lcommon bank top .25n
Lbulk top b1 10n
Rb b1 b2 .168
Cb b2 0 {3300e-6*fraction}
Lc top c1 .25n
Rc c1 c2 .15375
Cc c2 0 {10e-6*fraction}
Vgate control 0 {gate}
Bmute bank di I=v(bank,di)*(1e-10+v(control)/3.38)
Da di left DI_US1G
Db left 0 DI_US1G
Dc di right DI_US1G
Dd right 0 DI_US1G
{rectifier}
.temp {temp}
.options numdgt=10
.tran 0 {'180m 0 10u' if startup else '4.0131m 0 .25u'}
.save V(bank) I(Vout) I(Vfeed)
{metrics}
.end
"""


def test(model, rectifier, spec):
    source = deck(model,rectifier,spec)
    with TemporaryDirectory(prefix='renegade-bank-') as td:
        cir=Path(td)/'bank.cir'
        cir.write_text(source)
        run=subprocess.run([EXE,'-b',str(cir)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
        message=cir.with_suffix('.log').read_bytes().decode('utf-16le').lstrip('\ufeff')
        if run.returncode or 'Fatal Error:' in message or 'Timestep too small' in message:
            raise RuntimeError((spec,message[-1200:]))
    metrics={}
    for line in message.splitlines():
        match=re.match(r'^(\w+):\s+.*?=\s*('+NUMBER+r')\b',line,re.I)
        if match:
            metrics[match[1].lower()] = float(match[2])
    # WHEN statements are logged as V(bank)=<threshold> AT <time>.
    for name in ('ready','trip','floor'):
        when=re.search(r'^'+name+r':.*?\bAT\s*[= ]\s*('+NUMBER+')',message,re.M|re.I)
        if when:
            metrics[name]=float(when[1])
    assert ('endv' if spec[0]=='startup' else 'at3') in metrics,(spec,message[-900:])
    return dict(zip(('mode','temp_C','secondary_V','cap_fraction','input_limit_A'),spec),
                measurements=metrics,deck_sha256=sha256(source.encode()).hexdigest())


def main(model, rectifier):
    assert sha256(model.read_bytes()).hexdigest()==LIB_SHA
    raw=rectifier.read_bytes()
    assert sha256(raw).hexdigest()==RECT_SHA
    card='.MODEL DI_US1G'+raw.decode().split('.MODEL DI_US1G',1)[1]
    cases=list(product(('startup','mute','play','handover'),(-25,25,85,125),(2.9,3.5),(.8,1.2),(.19455,.25546)))
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(lambda s:test(model,card,s),cases))
    result=dict(regulator_model_sha256=LIB_SHA,rectifier_sha256=RECT_SHA,
                scope='LT1763 vendor model, behavioral upstream current limit and quiet bridge. '
                      'Transient bank current polarity is measured separately from input capacitor discharge.',
                rows=rows)
    (MODULE/'results/regulator-bank.json').write_text(json.dumps(result,indent=1)+'\n')


if __name__=='__main__':
    main(*(Path(p).resolve() for p in sys.argv[1:3]))
