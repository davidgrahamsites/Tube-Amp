"""Regenerate or compare the rapid-loss study. The prior controls stay read-only."""
from hashlib import sha256
from argparse import ArgumentParser
import json
import os
import subprocess

import edge
from transient import short,long
import reserve5

ROOT=edge.ROOT
PARENT=ROOT.parent
BASE=ROOT.parents[2]/'breaker/leakage'


def deck_tests():
    bounds=edge.calculate()
    worst=bounds['worst']
    corners=dict(nominal=bounds['nominal'],loaded=worst,**bounds['adverse'],
                 to_zero=edge.case(worst['sign'],hi=5.25,lo=0),
                 short_zero=edge.case(worst['sign'],hi=5.25,lo=0,ramp=100))
    rows={}
    for name,point in corners.items():
        samples=[short(point,h) for h in (.2,.05)]
        assert max(abs(samples[0][k]-samples[-1][k]) for k in ('clr_ns','rst_ns'))<.5
        rows[name]=dict(formula=point,samples=samples)
    assert all(s['reserve_ns']>0 for s in rows['loaded']['samples'])
    assert all(s['reserve_ns']<0 for s in rows['to_zero']['samples'])
    archive=[long(x) for x in edge.STEPS]
    fixed=[long(x,rows['loaded']['samples'][-1]) for x in edge.STEPS]
    assert all(r['edges'][1]['rail_V']>4.50 for r in fixed)
    assert max(r['fall_ns'] for r in fixed)<worst['latest_ns']
    return dict(bounds=bounds,transients=rows,prior=archive,revised=fixed)


def result():
    cases=deck_tests()
    hold=reserve5.matrix()
    settings=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
    port=json.loads(subprocess.check_output(['/usr/local/bin/python3','-B',str(ROOT/'port.py')],env=settings))
    sources=[ROOT/x for x in ('check.py','edge.py','transient.py','reserve5.py','port.py')]
    sources.extend([PARENT/'rearm.py',edge.BASE,BASE/'solve.py',BASE/'feed.py',BASE/'gate.py',
                    BASE/'evidence/final-0.json',BASE/'evidence/final-1.json'])
    return dict(task='FB-509',hardware=False,**cases,reservoir=hold,rearm=reserve5.start(),feed=port,
                sha256={str(f.relative_to(ROOT.parents[2])):sha256(f.read_bytes()).hexdigest() for f in sources})


def main():
    parser=ArgumentParser()
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--save',action='store_true')
    group.add_argument('--check',action='store_true')
    opt=parser.parse_args()
    data=result()
    path=ROOT/'evidence/ride.json'
    doc=json.dumps(data,indent=1,allow_nan=False)+'\n'
    if opt.save:path.write_text(doc)
    else:assert path.read_text()==doc,'Rapid loss result drift'
    print('64 limits, 20 edge runs, 2 failed controls, 2 revised, 8 reservoir runs, 4 prior feed comparisons')
    print('RESET (ns), rail V',[(r['fall_ns'],r['edges'][1]['rail_V']) for r in data['revised']])
    print('Prior complete feed times, µs',[x['feed_us'] for x in data['feed']])
if __name__=='__main__':main()
