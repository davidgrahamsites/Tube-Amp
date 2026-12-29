"""Check circuit identities and the observed pass or fail disposition of every retained run."""
from hashlib import sha256
import json,sys
from pathlib import Path
import guard_trial as g
import cases_guard,edge_cases,passive_choice,watch_cases,last_phase,port_meter,allowance,cold_start
D,E=g.HERE,g.E
def sha(f):return sha256(f.read_bytes()).hexdigest()
def get(s):return g.read(E/(s+'.json'))
def split(name):return sorted(get(name+'-0')+get(name+'-1'),key=lambda x:x['index'])
def checkcase(r,p):
    assert p==r['case'] and sha256(g.build(p).encode()).hexdigest()==r['hash']
    assert r['samples']>1000 and abs(r['end_s']-p.get('ms',4)*1e-3)<1e-10
    assert r['dt_s']<=p.get('ns',100)*1e-9+1e-12
    assert abs(r['charge_error_C'])<5e-9 and r['sense_error_V']<1e-8
    assert r['gate_peak_V']<30 and r['bias_peak_V']<20
    assert r['bias_peak_A']<=11/47+1e-6
    assert r['over300_us'] is None or r['rail_peak_V']>=300

def history():
    source=D.parent/'evidence'
    old=g.read(source/'summary.json')
    for key,value in old['records'].items():assert sha(source/key)==value
    past=g.read(source/'trip.json')
    backup=g.read(source/'backup.json')
    for i,r in enumerate(backup):
        prev=past[3+i*4]
        assert prev['case']['fault']=='bothOpen' and prev['drive_low_to_100uA_us'] is None
        assert prev['case']=={k:v for k,v in r['case'].items()if k!='backup'}
        assert r['shunt_command_to_100uA_us']<11
    return old

def review():
    history()
    base=split('runs')
    extra=get('more')
    choices=get('return')
    selected=split('witness')
    margin=get('timing')
    fixtures=[(base,cases_guard.jobs()),(extra,edge_cases.more()),(choices,passive_choice.compare()),
              (selected,watch_cases.cases()),(margin,last_phase.tests())]
    for items,conditions in fixtures:
        for row,(group,p) in zip(items,conditions,strict=True):
            assert group==row['group']
            checkcase(row,p)
    assert [len(x[0])for x in fixtures]==[58,18,28,32,3]
    # Keep expected negative controls in the log. An adverse model result is not a pass.
    for r in base:
        if r['group']in ('voltage','cap'):assert r['rail_peak_V']<297.4 and r['sense_to_off_us']<40
        if r['group']=='supervisor':assert (r['fault_to_off_us']>150)==r['case']['old']
    assert base[43]['latch_end_V']>.95 and base[44]['latch_end_V']>.95
    assert all(base[i]['over300_us'] is not None for i in (45,46,47,48))
    assert base[49]['sense_to_off_us']>150 and base[49]['rail_peak_V']<300
    assert base[50]['open_us'] is None and base[51]['open_us']<150
    assert extra[7]['latch_end_V']>.95 and extra[8]['latch_end_V']<.01
    assert all(r['fault_to_off_us']>150 for r in extra if r['group']=='late_guard')
    assert max(r['fault_to_off_us']for r in extra if r['group']=='phase')<146
    assert all(r['fault_to_off_us']<150 for r in choices if r['group']=='guard')
    assert selected[0]['latch_end_V']>.95 and selected[21]['latch_end_V']>.95
    assert all(selected[i]['latch_end_V']<.01 for i in (1,2,3))
    for i in (4,5,6,7,8,10,11,12,14,15,16,18,19,20,22,25,26,27,28,29,30):
        r=selected[i]
        assert r['fault_to_off_us']<150 and r['rail_peak_V']<300
        assert abs(r['switch_final_A'])<1e-4 and r['latch_end_V']<.01
    for i in (9,13,17):
        r=selected[i]
        assert r['static_to_off_us']>150 and r['full_to_off_us']<40
        assert r['boundary_us'] is None and r['open_us'] and r['rail_peak_V']<297.4
    for i in (23,24):
        r=selected[i]
        assert r['latch_end_V']<.01 and r['open_us'] is None and r['over300_us']
    assert margin[0]['fault_to_off_us']<150 and margin[2]['fault_to_off_us']>150
    assert abs(margin[0]['fault_to_off_us']-selected[29]['fault_to_off_us'])<.1
    assert margin[1]['rail_end_V']<g.CORNERS[0]['static'] and margin[1]['latch_end_V']<.01
    full=get('full')
    assert all(full[k]==v for k,v in cold_start.run(True).items())
    assert full['charge_screen'] and full['limits_met'] and full['latch_min_on_V']>.99
    assert full['prearm_V']<.01 and full['source_peak_V']<2 and abs(full['pre_end_V']-267.11)<.01
    assert full['comparator_max_V']<2.485
    audit=get('ports')
    for row,(i,p) in zip(audit,port_meter.selected(),strict=True):
        checkcase(row['actual'],p)
        m=row['readings']
        assert m['balance_A']<2e-6 and m['dark_error_A']<1e-12
        if i=='weak':
            assert m['weakest_bias_V']>5 and m['min_permission']>.99
        else:
            assert row['actual']['hash']==selected[i]['hash']
            assert abs(row['actual']['open_us']-selected[i]['open_us'])<.1
            assert abs(m['off']['channel_A'])<.0001<m['off']['port_A']
    data=allowance.calculate()
    allrows=base+extra+choices+selected+margin
    fullon=[r for r in selected if r['group']in ('supervisor','phase','refine')]
    voltage=[r for r in selected if r['group']=='voltage']
    subset=[r for r in selected if r['group']in ('empty','charged','low')]
    grouped=dict(base=len(base),edge=len(extra),receiver=len(choices),interlock=len(selected),late=len(margin),
        current_audit=len(audit),full_start=1)
    audit_ports=[r['readings']for r in audit if r['id']!='weak']
    original=[D.parent/f for f in ('deck.py','isolated.py','trip.py','coupled.py','evidence/summary.json')]
    sources=original+[g.SIM/n for n in ('preamp-low-sense.json','preamp-cut-driver.json','preamp-run-permit.json')]
    return dict(release=False,issued_change=False,hardware_verified=False,operation_authorized=False,
        completed=sum(grouped.values()),counts=grouped,budget=data,
        max_charge_error_C=max(abs(r['charge_error_C'])for r in allrows),
        max_series_error_V=max(r['sense_error_V']for r in allrows),
        worst_guard_us=max(r['fault_to_off_us']for r in fullon),phase_refined_us=margin[0]['fault_to_off_us'],
        latest_voltage_peak_V=max(r['rail_peak_V']for r in voltage),
        longest_static_us=max(r['static_to_off_us']for r in voltage),
        longest_overdrive_us=max(r['full_to_off_us']for r in voltage),
        maximum_veto_us=max(r['fault_to_off_us']for r in subset),
        peak_veto_W=max(r['switch_peak_W']for r in subset),
        peak_veto_J=max(r['switch_J']for r in subset),
        port_at_open_A=[min(r['off']['port_A']for r in audit_ports),max(r['off']['port_A']for r in audit_ports)],
        max_kcl_A=max(r['balance_A']for r in audit_ports),
        weak_bias_V=audit[-1]['readings']['weakest_bias_V'],
        sources={f.name:sha(f)for f in sources},scripts={f.name:sha(f)for f in sorted(D.glob('*.py'))},
        results={f.name:sha(f)for f in sorted(E.glob('*.json'))if f.name!='summary.json'})
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Use Python with assertions.')
    record=review()
    dest=E/'summary.json'
    if '--record'in sys.argv and not dest.exists():dest.write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')
    assert get('summary')==record
    print({k:v for k,v in record.items()if k not in ('sources','scripts','results','budget')})
