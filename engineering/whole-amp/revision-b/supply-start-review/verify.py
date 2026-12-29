"""Verify the archived cases against the B1 board and the regenerated netlists."""
from hashlib import sha256
import json
import sys
from board import HERE, E, check, digest
from supply import build
from trial import stress
from edge import edge
from crosscheck import crosscheck


def verify():
    source=check()
    assert len(source['checked'])==50
    jobs=[(f'{v}-{us}',build(v),v,us,10.8)
          for v,us in [(132,100),(242,100),(235.4,100),(132,50)]]
    jobs.extend([('turns',stress(132,False),132,100,9.7),
                 ('rearm',stress(132,True),132,100,9.7),
                 ('trap',crosscheck(),132,50,9.7),
                 ('edge',edge(),132,100,9.7)])
    rows={}
    hashes={}
    for name,(d,hz),v,us,stop in jobs:
        p=E/(name+'.json')
        r=rows[name]=json.loads(p.read_text())
        hashes[p.name]=digest(p)
        assert r['netlist_sha256']==sha256(d.encode()).hexdigest(),name
        assert r['line_V']==v and r['Hz']==hz and r['max_step_s']==us/1e6
        assert r['samples']>stop*1e6/us and abs(r['end_s']-stop)<1e-8
        assert 'ngspice-45.2' in r['version'][0]
        assert r['missing']['main_V']>r['warm']['main_mean_V']+15
        assert r['shed']['main_V']>r['warm']['main_mean_V']+15
        assert r['full']['main_V']<600 and r['full']['cap5_V']<16
        assert r['full']['port_V']<36 and r['warm']['heater5_rms_A']<4
        assert r['full']['bias_V']<200 and r['stored_V']['return']>1.5
        for cap in ['C29','C30']:
            assert r[cap]['kvl_V']<1e-6
        if stop==10.8:
            assert r['stored_V']['retry']>1.5 and r['stored_V']['end']>380
            assert max(r['blocked']['heater5_peak_A'],r['blocked']['winding_peak_A'])<1e-5
            assert r['full']['screen_V']<480
        else:
            assert 480<r['full']['screen_V']<510
    coarse,fine,corner,trap,reset,ramp=[rows[k] for k in
        ['132-100','132-50','turns','trap','rearm','edge']]
    for a,b in [(coarse,fine),(corner,trap)]:
        for k in ('screen_V','main_V','charge_gap_V','choke_gap_V'):
            assert abs(a['full'][k]-b['full'][k])<.20
        assert abs(a['forced']['heater5_peak_A']-b['forced']['heater5_peak_A'])<.4
    assert all(abs(trap[c]['charge_error_C'])<.2e-6 for c in ['C29','C30'])
    assert corner['forced']['heater5_peak_A']>50
    assert reset['forced']['heater5_peak_A']<2
    assert reset['forced']['winding_peak_A']>5
    assert ramp['forced']['winding_peak_A']<1
    assert reset['forced']['pair_reverse_V']>1000
    limits={str(c):600*(1-.01*max(0,c-85)) for c in (85,100,105)}
    peak=max(r['full']['screen_V'] for r in rows.values())
    return dict(scope='B1 simulations only. No hardware or release.',board=source,
        runs=len(jobs),run_sha256=hashes,code_sha256={p.name:digest(p) for p in sorted(HERE.glob('*.py'))},
        C26_rated_V=limits,C26_peak_V=peak,C26_margin_V={c:z-peak for c,z in limits.items()},
        C26_zero_margin_surface_C=85+100*(1-peak/600),
        blocked_retry_cases=4,distinct_line_settings=3,conditional_105C_exceedances=4,
        notes=['Use trap.json for charge balance. Coarse Gear traces fail the independent net charge integral.',
               'The ideal contact spike changes with the line edge. Keep restart inhibited.'])


if __name__=='__main__':
    out=verify()
    p=E/'results.json'
    if sys.argv[1:]==['--record']:
        p.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    assert json.loads(p.read_text())==out
    print('Verified',out['runs'],'decks and receipts.',out['C26_margin_V'])
