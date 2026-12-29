"""Rebind all dual pickup records and reject false clearances."""
from pair import HERE, jobs, model, json, hashlib
import sys
from divider_bounds import bounds

def check():
    evidence=HERE/'evidence'
    assert json.loads((evidence/'bounds.json').read_text())==json.loads(json.dumps(bounds()))
    results=json.loads((evidence/'pair.json').read_text())
    assert not results['release'] and not results['hardware_verified']
    all_cases=list(jobs())
    assert len(results['rows'])==len(all_cases)==21
    passed=[]
    failed=[]
    for (fault,p),row in zip(all_cases,results['rows']):
        assert (fault,p)==(row['test'],row['case'])
        assert row['deck']==hashlib.sha256(model(fault,p).encode()).hexdigest()
        assert row['step_s']<=p.get('ns',100)*1.0001e-9
        assert abs(row['end_s']-p.get('ms',4)*.001)<1.e-10
        assert row['charge_error_C']<1e-9
        a,b=row['a_us'],row['b_us']
        if fault=='start':
            assert a is b is None and row['last_latch_V']>.95
        elif fault in ('blind_both','jam'):
            assert row['channel_off_us'] is None and row['peak_V']>300
            assert (fault=='jam')==(a is not None and b is not None)
            failed.append(row['peak_V'])
        else:
            assert (a is None)==(fault in ('open_A','short_low_A'))
            assert (b is None)==(fault in ('open_B','high_ref_B'))
            delay=row['channel_off_us']-min(x for x in (a,b)if x is not None)
            assert delay==row['delay_us'] and 0<delay<150
            assert row['last_latch_V']<.1 and row['peak_V']<297.4
            passed.append(row)
    assert len(passed)==16 and len(failed)==4
    repeated=[r for r in passed if r['test']=='open_A' and r['case']['law']==1]
    assert len(repeated)==2 and abs(repeated[0]['delay_us']-repeated[1]['delay_us'])<2
    print('21/21 including 4 expected failures. Peak, delay, repeat',
          max(r['peak_V'] for r in passed),max(r['delay_us']for r in passed),[r['delay_us']for r in repeated])
if __name__=='__main__':
    assert __debug__ and len(sys.argv)==1
    check()
