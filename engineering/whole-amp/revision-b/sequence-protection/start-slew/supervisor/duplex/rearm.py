"""Test a separately powered control reset. Keep the earlier CB-503 files and model intact."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parent
WHOLE=ROOT.parents[4]
CTL=WHOLE/'control-switching'
SRC=CTL/'results/u3-reset-window.json'
CONTRACT=CTL/'brownout-contract.json'
MODEL=CTL/'models/TPS389001_TRANS.LIB'
DEC=json.loads(SRC.read_text())
CON=json.loads(CONTRACT.read_text())
assert sha256(MODEL.read_bytes()).hexdigest()==CON['model_sha256']
_saved=sys.path[:]
try:
    sys.path.insert(0,str(WHOLE/'tools'))
    import spice_runtime as sp
finally:
    sys.path[:]=_saved


def fixture(vdd,top,floor,ramp,step):
    # Exercise a held 3.3 V reset IC even when 5 V collapses to zero.
    high=.002+ramp
    low=.044+ramp
    back=.047+2*ramp
    stop=.10
    cards=f"""CB-353 standby 5 V reset alternative
.include "{MODEL}"
Vaux supply 0 PWL(0 0 0.0001 {vdd})
Vrail rail 0 PWL(0 0 .002 0 {high} {top} .044 {top} {low} {floor} {low+.003} {floor} {back} {top} .10 {top})
Rtop rail tap 30100
Rbot tap 0 10000
Cs tap 0 100p
Ct ct 0 16n
Rpull rail rst 10200
Rload rst 0 100000
Cload rst 0 50p
Bload rst 0 I=30u*min(1,max(0,v(rst)/.30))
Xreg rst ct supply supply tap 0 TPS389001_TRANS
.save v(rail) v(rst) v(tap)
.tran {step} {stop} 0 {step}
.end"""
    sp.cmd('destroy all')
    sp.load(cards)
    sp.cmd('run')
    t=sp.vector('time')
    rail=sp.vector('rail')
    rst=sp.vector('rst')
    assert t[-1]>stop-1e-8,sp.logs[-10:]
    state=False
    edges=[]
    for i in range(len(t)):
        if not state and rst[i]>3.675:
            state=True
        elif state and rst[i]<.70:
            state=False
        else:continue
        edges.append(dict(time_ms=t[i]*1000,high=state,rail_V=rail[i]))
    assert [v['high'] for v in edges]==[True,False,True],edges
    up=[v*1000 for i,v in enumerate(t) if i and rail[i-1]<4.63957<=rail[i]]
    assert len(up)==2
    waits=[a['time_ms']-b for a,b in zip(edges[::2],up)]
    assert all(12<x<28 for x in waits)
    return dict(vdd=vdd,high_V=top,low_V=floor,ramp_s=ramp,step_s=step,points=len(t),
                edges=edges,release_from_nominal_ms=waits,reset_by_4p5=edges[1]['rail_V']>=4.5,
                digest=sha256(cards.replace(str(MODEL),MODEL.name).encode()).hexdigest())


def supplier():
    cases=[(3.3,4.75,4.52,.010),(3.3,4.75,4.40,1e-6),(3.3,5.25,4.40,.010),
           (3.234,4.75,4.40,.001),(3.366,4.75,4.4,.001)]
    return [fixture(*case,step) for case in cases for step in (10e-6,2e-6)]
