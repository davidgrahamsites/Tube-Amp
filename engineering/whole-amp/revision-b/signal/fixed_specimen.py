"""Test one frozen T05 specimen at other frequencies. No recalibration between tones."""
from pathlib import Path
from unittest.mock import patch
import sys
import leg_review as review
from leg_review import v,rm,read,sha

SOURCE=review.FULL
STEPS={20:1200,1000:1200,20000:2400}
ORIGINAL=v.build
KEY=sha(Path(__file__))


def cases(anchor,target):
    assert anchor!=target and target in STEPS and anchor in STEPS
    data=read(SOURCE)
    assert not data['release']and not data['hardware_verified']
    assert data['generator']==v.inputs()
    for row in data['cases']:
        if row['request']['hz']!=anchor:continue
        job=dict(row['request'],hz=target,steps=STEPS[target],anchor_Hz=anchor,
                 fixed_fit=row['fit']['final'],runner=KEY,source=sha(SOURCE))
        yield row,job


def build(folder,job):
    src={k:val for k,val in job.items() if k not in ('anchor_Hz','fixed_fit','runner','source')}
    src.update(hz=job['anchor_Hz'],steps=STEPS[job['anchor_Hz']])
    cold,hot,original,meta=ORIGINAL(folder,src)
    assert meta['final']==job['fixed_fit']
    before=rm.trial.signal_source('pedal',src['hz'],1.35)
    after=rm.trial.signal_source('pedal',job['hz'],1.35)
    result=rm.trial.change(hot,'VINPUT pedal 0 DC 0 AC 1',after)
    assert before!=after and result.count(after)==1 and result.replace(after,before)==original
    return cold,hot,result,dict(meta,transient=rm.fixture_hash(result))


def check(reference,row):
    original=reference['request']
    q=row['request']
    assert (q['anchor_Hz'],q['fixed_fit'])==(original['hz'],reference['fit']['final'])
    assert all(original[k]==q[k]for k in original if k not in ('hz','steps'))
    assert q['hz']!=original['hz'] and q['steps']==STEPS[q['hz']]
    assert row['fit']['transient']!=reference['fit']['transient']
    assert row['fit']==dict(reference['fit'],transient=row['fit']['transient'])
    return review.check(row)


def run(folder,a,b,verify):
    meter=v.Session(folder)
    assert meter.fb==read(SOURCE)['reported']
    n=0
    with patch.object(v,'build',build):
        for ref,q in cases(a,b):
            r=meter.get(q,verify)
            m=check(ref,r)
            n+=1
            print('fixed_specimen.py',a,b,n,m['name'],m['margin_V'],m['demand_W'],flush=True)
    assert n==18 and sha(Path(__file__))==KEY


if __name__=='__main__':
    for arg in sys.argv[2:]:
        if arg!='--check':run(Path(sys.argv[1]),*map(int,arg.split(':')),'--check'in sys.argv)
