"""Test startup at two adjacent maximum steps. Keep the timed-out tolerance test unscored."""
from pathlib import Path
import sys
import json
import u4_trace as u

SETTINGS='reltol=1e-5 abstol=1e-11 vntol=1e-7'


def run(folder):
    assert u.hashfile(u.src.MODEL)==u.src.MODEL_HASHES['LT3086.sub']
    cases=json.loads(u.replay.limits.RAMP.read_text())['rows']
    measurements=[]
    for i in (50,51):
        raw=u.run(folder,cases,('original',3,''),i)
        tight=u.run(folder,cases,('tight',.5,SETTINGS),i)
        fine=u.run(folder,cases,('half step',.25,SETTINGS),i)
        assert raw['stages'][1]['excess_A']>1.e-5
        for v in (raw,tight,fine):
            assert v['minimum_late_V']>=11.4 and v['maximum_V']<=12.6
        delta={}
        for field in ('maximum_V','minimum_late_V'):
            delta[field]=fine[field]-tight[field]
        for stage in (0,1):
            for k in ('peak_A','peak_W','total_mJ','maximum_error_A'):
                delta[f"stage{stage+1}_{k}"]=fine['stages'][stage][k]-tight['stages'][stage][k]
        measurements.append(dict(index=i,raw=raw,tight=tight,fine=fine,change=delta))
    files=[Path(__file__),Path(u.__file__),Path(u.src.__file__),Path(u.replay.__file__),u.src.MODEL,u.replay.limits.RAMP]
    out=dict(comparisons=measurements,hashes={q.name:u.hashfile(q) for q in files},
        unscored=[dict(index=50,step_us=.5,reltol=1.e-7,reason='Exceeded 800 s before returning data. The paired case at this tolerance did not run.')],
        scope='64-bit raw probes. Original maximum step 3 us and original tolerances. Change the step from 0.5 us to 0.25 us with tighter solver tolerances held constant. Use selected samples only. No model claim between time points.',
        hardware_verified=False,release=False)
    (u.E/'u4-resolution.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    print([m['change'] for m in measurements])


if __name__=='__main__':run(Path(sys.argv[1]))
