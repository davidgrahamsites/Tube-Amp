"""Verify trial-only boundaries, input circuits and independent checks. Never run a transient here."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import math
import sys
import coupled
import deck
import isolated
import trip
import backup

D=deck.HERE
E=isolated.E
m=deck.original.m
def read(name):return json.loads((E/(name+'.json')).read_text())
def sha(f):return sha256(f.read_bytes()).hexdigest()
def net(s):return sha256(s.encode()).hexdigest()

def startup_checks():
    control=coupled.original['actual']
    assert 40 < control['regulator']['peak_abs_V'] < 49
    assert 16e-6 < control['first_40V_s'] < 17e-6
    for name,job in coupled.JOBS.items():
        r=read(name)
        assert r['case']==job and r['limits_met'] and r['charge_screen'] and r['max_port_KCL_A']<2e-6
        assert all(r[k]==v for k,v in coupled.run(job,True).items())
        assert r['net_sha256']==r['trial_sha256'] and r['post_samples']>1000
        assert r['regulator']['peak_abs_V']<40 and r['max_abs_Vgs_V']<20
        assert max(r['regulator']['peak_abs_A'],r['input_A'],r['cutoff']['peak_abs_A'])<.1
        assert r['over_13V_A']<.025 and r['end_drop_V']<3
    assert read('healthy')['source_sha256']==read('full')['source_sha256']
    assert read('late')['source_sha256']==coupled.original['candidate']
    full=read('full')
    assert abs(full['pre_end_V']-267.11)<.01 and 1.33<full['t95_s']<1.34
    assert full['pass_parts'][0]['energy_J']>21 and full['cutoff']['energy_J']>.098

def isolated_checks():
    rows=read('isolated')
    jobs=list(isolated.jobs())
    assert len(rows)==len(jobs)==63
    failed=[i for i,r in enumerate(rows) if 'incomplete' in r]
    assert failed==[10,22,34,60,61,62]
    for r,(group,case,step) in zip(rows,jobs,strict=True):
        assert r['case']==case and r['group']==group and r['max_step_s']==step*1e-6
    assert rows[0]['switch_A']>43 and rows[1]['reg_delta_V']>40
    assert rows[2]['reg_delta_V']<40 and rows[2]['input_A']>.72 and rows[2]['over13_A']>.1
    assert rows[3]['input_A']>.73 and rows[4]['input_A']>.25
    assert rows[5]['opening_us'] is None and rows[5]['current_after_150us_A']>.044
    retries=read('retry')
    be=read('first-order')
    wire=read('wire')
    assert len(retries)==24 and all('incomplete' in r for r in retries)
    assert len(be)==22 and len(wire)==6 and all('incomplete' not in r for r in wire)
    for key,group in [('trap',retries),('be',be),('short_exact',wire)]:
        for r in group:
            i=r['index']
            expected=dict(rows[i]['case'],**{key:r['case'][key]})
            assert r['case']==expected and (key=='trap' or expected[key])
            if key=='short_exact':assert i in (10,22,34)
    allrows=rows+retries+be+wire
    for r in allrows:
        if 'incomplete' in r:continue
        assert net(deck.build(r['case']))==r['circuit_sha256'] and r['port_kcl_A']<2.e-6
    good=[r for r in allrows[6:] if 'incomplete' not in r]
    for r in good:
        assert abs(r['end_s']-deck.STOP)<1.e-9
        assert r['input_A']<.1 and r['switch_A']<.1 and r['reg_A']<.1
        assert r['reg_delta_V']<40 and r['over13_A']==0 and r['pass_gate_V']<20
        assert r['max_switch_gate_V']<30 and r['switch_V']<950
        assert r['opening_us']<150 and r['current_after_150us_A']<.0001
        assert abs(r['active_endpoint_drop_V'])<20 and abs(r['parallel_Qerr_C'])<5e-9
    keys='input_A switch_A reg_A reg_delta_V pass_gate_V max_switch_gate_V opening_us switch_J switch_only_W source_pair_W sink_A port_kcl_A parallel_Qerr_C'.split()
    diff=[abs(r['input_A']-rows[r['index']]['input_A']) for r in be if 'incomplete' not in r]
    assert max(diff)<.0001
    return dict(attempts=len(allrows),interrupted=sum('incomplete' in r for r in allrows),
        isolated_groups=dict(Counter(r['group'] for r in rows)),initial_interrupted_indices=failed,
        controls=6,screened_runs=len(good),exact_wire_complete=sum('incomplete' not in r for r in wire),
        first_order_change_A=max(diff),peaks={k:max(abs(r[k])for r in good)for k in keys})

def trip_checks():
    rows=read('trip')
    good=[]
    failed=[]
    for r,p in zip(rows,trip.jobs(),strict=True):
        assert r['case']==p and r['sha256']==net(trip.circuit(p))
        if p['fault']=='bothOpen':
            assert r['drive_low_to_100uA_us'] is None and r['current_150us_A']>.17
            failed.append(r['current_150us_A'])
        else:
            assert r['drive_low_to_100uA_us']<11 and abs(r['current_150us_A'])<.0001
            good.append(r['drive_low_to_100uA_us'])
    assert len(good)==9 and len(failed)==3 and trip.bound(150)<300<trip.bound(450)
    threshold=1e6*646*45e-6*math.log((550-297.4)/(550-300+550e-9/45e-6))
    assert abs(trip.bound(threshold)-300)<1e-8
    return dict(opened=9,failed=3,max_low_to_100uA_us=max(good),failed_150us_A=failed,
                peak150_V=trip.bound(150),peak450_V=trip.bound(450),to_300_V_us=threshold)

def summary():
    startup_checks()
    iso=isolated_checks()
    opened=trip_checks()
    times=[]
    for r,p in zip(read("backup"),backup.cases(),strict=True):
        assert r['case']==p and r['sha256']==net(trip.circuit(p))
        assert abs(r['current_150us_A'])<1.e-6 and r['shunt_command_to_100uA_us']<11
        times.append(r['shunt_command_to_100uA_us'])
    assert len(times)==3
    ids=[coupled.MODEL,coupled.BEFORE,m.bank.REFERENCE,m.legacy.HD/'sources/ATL431A_TRANS.LIB',
         *[Path(obj.__file__)for obj in (m,m.legacy,m.bank,m.sp,deck.original,coupled.startup,coupled.startup.tap)]]
    assert len(ids)==len(set(f.name for f in ids))
    charge=2*39.6e-9*11+10e-9
    return dict(issued_change=False,operation_authorized=False,release=False,hardware_verified=False,
           total_attempts=iso['attempts']+len(coupled.JOBS)+12+len(times),
           completed=iso['attempts']-iso['interrupted']+len(coupled.JOBS)+12+len(times),
           cold_132V=list(coupled.JOBS),isolated=iso,trip=opened,
           backup=dict(**backup.proof(),retests=len(times),shunt_to_100uA_us=max(times)),
           driver=dict(added_charge_plus_typical_C=charge,effective_CDIV_each_F=2*charge/.5),
           sources={f.name:sha(f) for f in ids},scripts={f.name:sha(f) for f in sorted(D.glob('*.py'))},
           records={f.name:sha(f) for f in sorted(E.glob('*.json')) if f.name!='summary.json'})
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable Python assertions.')
    record=summary()
    dest=E/'summary.json'
    if '--record' in sys.argv and not dest.exists():
        dest.write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')
    assert read('summary')==record
    print(json.dumps({k:v for k,v in record.items() if k not in ('sources','scripts','records')},indent=1))
