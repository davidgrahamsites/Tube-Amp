"""Check the RC paths with ngspice and the old latch behavior with the project adapters."""
import sys
from hashlib import sha256
from itertools import product
from math import log
import json

import envelope as e

_saved = sys.path[:]
try:
    sys.path.insert(0, str(e.TOOLS))
    import check_preamp_run_permit as permit
    import check_preamp_mains_clear as mains
    import spice_runtime as sp
finally:
    sys.path[:] = _saved


def trace(b, early):
    """All nodes begin at the charged healthy limit. Apply each disturbance at zero."""
    deck = ['T06 permit front end', '.options reltol=1e-8 chgtol=1e-18 abstol=1e-15 method=gear']
    targets = {}
    for row in b['rows']:
        w = row['witness']
        t,r = w['top_ohm'], w['bottom_ohm']
        leak = w['input_leak_A']
        g = r/(r+t)
        v = g*(w['initial_V']-leak*t)
        trip = w['threshold_V']-e.OD
        levels = dict(step=w['step_V'],short=0.,opened=None)
        if row['name']=='raw':
            levels['prior'] = early['rows'][0]['old_max_V']
        for fault,level in levels.items():
            node = row['name']+fault
            deck += [f'Rbot{node} {node} 0 {r}',f'I{node} {node} 0 {leak}',f'C{node} {node} 0 {e.C} IC={v}']
            if level is None:
                final,tau = -leak*r,e.C*r
            else:
                deck += [f'V{node} v{node} 0 {level}',f'Rtop{node} v{node} {node} {t}']
                final,tau = g*(level-leak*t),e.C*g*t
            at = tau*1e6*log((v-final)/(trip-final))
            if fault=='step':
                assert abs(at-w['driven_OD_us'])<1e-9
            if fault=='prior':
                assert abs(at+b['logic']['active_us']-early['rows'][0]['max_step_from_old_max_us'])<1e-9
            targets[node] = trip,at
    for node,pf in (('lead',15),('wire',50)):
        deck += [f'R{node} {node} 0 39390',f'C{node} {node} 0 {pf}p IC={e.VMAX}',f'I{node} 0 {node} 15u']
        targets[node] = .70,b['logic']['open_to_input_us']*pf/50
    deck.append('.end')
    return '\n'.join(deck),targets


def spice(b,early):
    deck,targets = trace(b,early)
    result = []
    version, = [line.strip(' *') for line in sp.logs if 'ngspice-' in line]
    sp.load(deck)
    for step in (5,1):
        sp.cmd(f'tran {step}n 10u 0 {step}n uic')
        times = sp.vector('time')
        assert times[-1] >= 9.999999e-6
        rows = {}
        for node,(threshold,expected) in targets.items():
            val = sp.vector(node)
            i = next(i for i,v in enumerate(val) if v<=threshold)
            assert i>0 and max(val[i:])<=threshold
            at = 1e6*(times[i-1]+(times[i]-times[i-1])*(val[i-1]-threshold)/(val[i-1]-val[i]))
            rows[node] = dict(target_V=threshold,expected_us=expected,observed_us=at,error_ns=(at-expected)*1e3)
        err = max(abs(row['error_ns']) for row in rows.values())
        assert err < .1, err
        result.append(dict(step_ns=step,samples=len(times),paths=len(rows),max_error_ns=err,rows=rows))
        sp.cmd('destroy all')
    assert not any('error' in s.lower() or 'aborted' in s.lower() for s in sp.logs),sp.logs[-12:]
    return dict(engine=version,deck_sha256=sha256(deck.encode()).hexdigest(),trials=result)


def recovery():
    for r in e.PERMIT['rows']:
        old = permit.replay(r['case'], r['release_s'], r['sense_assertion_trial_s'], r['reference_above_threshold_at_s'])
        assert json.loads(json.dumps(old))==r
    # Reuse all eight CB-340 clock patterns with the original recovery delay.
    cases = sorted(set(r['case'] for r in e.PERMIT['rows']))
    changed = [permit.replay(c,t,e.LIMIT_US*1e-6,ref) for c,t,ref in product(cases,(.012,.028),(.015,.065))]
    assert len(changed)==32
    original = e.CLEAR['controls']
    for name,signals in dict(main_only=(0,1,1),control_5V_only=(1,0,1),overvoltage=(1,1,0),
                             complete_loss=(0,0,0)).items():
        assert mains.logic(mains.fault_trace(*signals))==original[name]
    return dict(archived_CB340=64,archived_CB357=len(original),replayed_CB340=len(changed),
                patterns={r['case']:r['edges_s_and_enable'] for r in changed})


def latch(b,early):
    """Use the existing D latch with the new asynchronous permission in series."""
    timings={r['name']:r['max_permit_us'] for r in b['rows']}
    timings.update(raw_prior=early['rows'][0]['max_step_from_old_max_us'],wire=b['max_open_output_us'],
                   cmp_wire=b['logic']['comparator_lead_open_us'],all_rails=min(timings.values()),reserve=e.LIMIT_US)
    # Early rearm, held request during recovery, then a new qualified edge.
    # One test intentionally keeps the original permission healthy throughout.
    rows=[]
    for (case,delay),slow_ms in product(timings.items(),(0,12,28)):
        fast_low=100+delay
        valid=200+slow_ms*1000
        events=[(0,1,1,0),(30,1,1,1),(50,1,1,0),(100,1,1,0),(fast_low,0,1,0),
                (120,0,not slow_ms,1),(valid,1,1,1),(valid+5,1,1,0),(valid+10,1,1,1)]
        states=permit.latch_sequence([(not(fast and old),ck,True) for _,fast,old,ck in events])
        assert [int(x) for x in states]==[0,1,1,1,0,0,0,0,1]
        rows.append(dict(fault=case,release_ms=slow_ms,clear_us=fast_low,after_recovery=states[-3],
                         fresh_edge_us=valid+10))
    # Truth table at the six comparator inputs and at the two combination gates.
    def tree(bits):
        return all(bits[:3]) and all(bits[3:])
    inputs=list(product((False,True),repeat=6))
    assert sum(tree(i) for i in inputs)==1
    stuck=[tree(tuple((j!=i) or (j==stuck_at) for j in range(6))) for i in range(6) for stuck_at in range(6)]
    assert sum(stuck)==6
    return dict(timed=len(rows),cases=timings,table_entries=len(inputs),ready=1,
                single_loss_with_one_high=len(stuck),missed_when_failed_channel_stuck_high=sum(stuck),
                first=rows[0],last=rows[-1])
