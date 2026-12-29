"""Reduce the two final 100 ms windows without assigning a speaker the resistor's rating."""
from itertools import product
from hashlib import sha256
from pathlib import Path
from math import isclose
import json

R=Path(__file__).resolve().parents[1]
E=R/'evidence'
LINES=(108,120,132,198,220,235.4,242)
LIMITS=dict(slow_A=.275,fast_A=.45)
LIMS=('a','b')
DIRS=[R/'power',R/'signal',E,R.parent/'tools',R.parent/'simulation']


def sha(p):
    return sha256(Path(p).read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def close(a,b,eps=1.e-8):
    assert isclose(a,b,abs_tol=eps,rel_tol=1.e-10),(a,b)


def files(hashes):
    for name,digest in hashes.items():
        assert any((d/name).is_file() and sha(d/name)==digest for d in DIRS),name


def pair(runs,drive):
    assert [v['steps_per_cycle'] for v in runs]==[128,256]
    assert all(r['input_mVpk']==drive and r['duration_s']==.9 for r in runs)
    assert len({r['applied_deck_sha256'] for r in runs})==1
    return runs[0]['applied_deck_sha256']


def phases(s):
    expected=set(product(('previous','final'),(0,1),(-250,0,250)))
    got=[(q['block'],q['adc_phase'],q['heater_skew_us']) for q in s['phase_cases']]
    assert len(got)==12 and set(got)==expected
    for tag in ('previous','final'):
        for k in LIMITS:
            close(s[tag][k],max(r[k] for r in s['phase_cases'] if r['block']==tag))
    assert s['slow_limit_A']==.275 and s['fast_limit_A']==.45


def common(records,line):
    for r in records:
        assert r['frequency_Hz']==(60 if line<150 else 50)
        phases(r)
        c=r['cutoff']
        assert c['first']<1.e-6 and c['last']>=.9-1.e-9 and len(c['inner'])==4
        assert max(v[1] for v in c['inner'].values())<-10 and c['samples']>100000
        g=r['guard']
        assert g['resistance_ohm']==78400 and g['clamp_V']==10.
        close(g['old_monitor_mA']*76.95+8,g['mean_mA']*78.4+10,1.e-3)
        assert g['mean_W']+1.e-8>=.0784*g['mean_mA']**2
        assert len(r['stress'])==2
    sensors={key:max(j[key] for r in records for j in r['phase_cases']) for key in LIMITS}
    tube=[x[side] for r in records for x in r['stress'] for side in LIMS]
    worst=lambda key,kind:max(t[key][kind] for t in tube)
    metrics=dict(sensors=sensors,within_current=all(sensors[k]<LIMITS[k] for k in LIMITS),
                 samples=sum(r['cutoff']['samples'] for r in records),
                 least_negative_V=max(u[1] for r in records for u in r['cutoff']['inner'].values()),
                 hottest_plate_W=worst('plate_W','mean'),highest_plate_V=worst('plate_V','max'),
                 mean_plate_V=worst('plate_V','mean'),highest_grid_cathode_V=worst('gk_V','max'),
                 hottest_screen_feed_W=worst('screen_feed_W','mean'),screen_resistor_W=worst('screen_R_W','mean'),
                 screen_peak_V=worst('screen_V','max'),damper_W=max(r['control']['damper_Vrms']**2/4.7 for r in records),
                 fallback_W=max(r['guard']['mean_W'] for r in records),
                 maximum_fallback_mA=max(r['guard']['max_mA'] for r in records),
                 mean_increment_mA=max(r['guard']['extra_at_same_rail_mA'] for r in records))
    for steps,rec in zip((128,256),records,strict=True):
        assert max(v['highest_timestep_s'] for v in rec['stress'])<1/(1000*steps)+1.e-12
    return metrics
