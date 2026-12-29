"""Evaluate a scheduled reserve-capacitor test. Do not grant hardware authority.
All input voltages are calibrated, positive magnitudes referred to physical nodes.
"""
from pathlib import Path
import sys
import math
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
import bias_reserve_measurement as m

RATE=4000
FIELDS=('ticks','source_V','grid_V','cap_V','shunt_V','valid')
# Index 200 is the load command. Capture before and through the end of the pulse.
COUNT=401
PRE=slice(0,200)
MID=slice(220,381)


def fail(reason):
    return dict(result=reason,valid_proof=False)


def evaluate(stream,recovered):
    if not isinstance(stream,dict) or set(stream)!=set(FIELDS) or type(recovered) is not bool:
        return fail('schema')
    try:
        arr=[np.asarray(stream[k]) for k in FIELDS]
    except (ValueError,TypeError):
        return fail('encoding')
    if any(a.shape!=(COUNT,) for a in arr):return fail('length')
    ticks,*voltages,ok=arr
    if ok.dtype.kind!='b' or not ok.all():return fail('bad frame')
    if ticks.dtype.kind not in 'iu' or int(ticks[0])<0 or any(int(v)!=int(ticks[0])+i for i,v in enumerate(ticks)):
        return fail('discontinuous')
    if any(v.dtype.kind not in 'iuf' or not np.isfinite(v).all() for v in voltages):
        return fail('nonfinite or nonnumeric')
    pre,grid,cap,shunt=[v.astype(float) for v in voltages]
    if any(np.any((v<0.)|(v>48.-m.VERR)) for v in (pre,grid,cap)):
        return fail('terminal outside range')
    if np.max(abs(shunt))>5:return fail('shunt outside range')
    if not recovered:return fail('recovery absent')
    if min(pre[PRE].min(),grid[PRE].min(),cap[PRE].min())<35.+m.VERR:
        return fail('initial voltage')
    if min(pre.min(),grid.min())<30.+m.VERR:return fail('loss of bias')
    # Cover the entire off-current bound with shunt voltage and resistance error.
    idle=(np.max(abs(shunt[PRE]))+m.SHUNT_ERR)/(m.RSH*.999)
    if idle>50e-6:return fail('idle current')
    lo=(shunt[MID].min()-m.SHUNT_ERR)/(m.RSH*1.001)
    hi=(shunt[MID].max()+m.SHUNT_ERR)/(m.RSH*.999)
    if lo<.8e-3 or hi>2.2e-3:return fail('test current')
    x=np.arange(COUNT,dtype=float)/RATE
    obs=m.capacitance(x[MID],grid[MID],cap[MID],shunt[MID])
    if not obs or not all(math.isfinite(x) for x in obs.values()):
        return fail('estimate')
    if not (0.<obs['lower_uF']<=obs['estimated_uF']<=obs['upper_uF']):
        return fail('order')
    passed=bool(obs['lower_uF']>=m.MIN_C and obs['upper_uF']<=m.MAX_C)
    return dict(result='within window' if passed else 'capacitance',valid_proof=passed,
                bounds=obs,idle_limit_A=float(idle),pulse_low_A=float(lo),pulse_high_A=float(hi))
