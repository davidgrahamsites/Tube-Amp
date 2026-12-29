"""Check each transient against its exact fixture, margins and rejected controls."""
import hashlib,json,sys
from unittest.mock import patch
import auxiliary as a
import cases,matrix,paired,exercise,return_path,qualify,budget,arm,lock

def read(name):
    return json.loads((a.E/(name+'.json')).read_text())

def group(rows,key):
    return [r for r in rows if r['group']==key]

def verify(names,fn,primary):
    rows=sorted([r for name in names for r in read(name)],key=lambda r:r['index'])
    with patch.object(a,'primary',primary):
        for i,((kind,p),r) in enumerate(zip(fn(),rows,strict=True)):
            assert (r['index'],r['group'],r['params'])==(i,kind,p)
            net=a.build(p)
            assert r['deck']==hashlib.sha256(net.encode()).hexdigest(),(names,i)
            assert abs(r['first_V']-p.get('initial',285.424))<.001
            assert abs(r['charge_error_C'])<1e-9 and r['step_s']<=1.001e-9*p.get('ns',100)
            assert abs(r['end_s']-.001*p.get('ms',.6))<1e-10 and r['samples']>1000
    return rows

def last(r):
    assert r['port_us'] is not None and abs(r['port_tail_A'])<1e-4
    return r['port_us']-100

def high(rows,name):return max(r[name] for r in rows)

def tests():
    old=verify(['cases-0','cases-1','cases-2'],cases.jobs,a.primary)
    m=verify(['pair-0','pair-1'],matrix.suite,paired.split)
    x=verify(['exercise'],exercise.jobs,paired.split)
    ret=verify(['return'],return_path.jobs,return_path.model)
    q=verify(['qualify'],qualify.jobs,return_path.model)
    assert [len(i) for i in [old,m,x,ret,q]]==[70,98,42,48,84]
    for table,idx in [(old,52),(m,93)]:
        assert [r['index'] for r in table if r['restart']]==[idx]
        assert all(r['peak_V']>300 and r['port_us'] is None for r in group(table,'defeat'))
        assert last(group(table,'late')[0])>150
    assert old[68]['gate_V'][1]>3 and old[68]['peak_A']>.01
    assert all(r['peak_A']<1e-8 and r['gate_V'][1]<3 for r in group(m,'dark'))
    for r in m:
        if r['group'] in ('late','retry','defeat','dark'):continue
        assert r['gate_before_fault_V']>8 and r['peak_V']<300 and r['end_latch_V']<.01
        if r['group']=='backup_short':
            assert r['main_off_us']-100<150 and 1e-4<r['port_tail_A']<1.001e-4 and r['port_us'] is None
        else:assert 0<r['port_delay_us']<150 and abs(r['port_tail_A'])<1e-4
    assert all(r['peak_V']<300 for r in x)
    assert all(0<last(r)<150 for r in x if not r['params'].get('aux_weld'))
    assert [r['index'] for r in ret if r['port_us'] is None]==[13,27,41]
    assert [r['index'] for r in ret if r['port_us'] and last(r)>150]==[46]
    assert max(abs(r['port_tail_A'])for r in group(ret,'reverse'))<.0001
    limits={}
    for delay in (10,60,80,90):
        sub=[r for r in q if r['params']['monitor']==delay]
        assert len(sub)==(18 if delay==90 else 22)
        assert all(r['peak_V']<300 and last(r)>0 for r in sub)
        limits[str(delay)]=dict(runs=len(sub),missed=sum(last(r)>150 for r in sub),
            port_us=max(map(last,sub)),margin_us=150-max(map(last,sub)),
            worst=max(sub,key=last)['index'],max_tail_uA=1e6*max(abs(r['port_tail_A']) for r in sub))
    assert [v['missed'] for v in limits.values()]==[0,0,1,6]
    armrows=read('arm')
    locked=read('lock')
    assert [r['p'] for r in armrows]==list(arm.jobs())
    assert [r['p'] for r in locked]==list(lock.jobs())
    assert len(armrows)==16 and len(locked)==40
    assert sum(r['latch']<.5 for r in armrows)==2
    assert all(r['latch']>.9 and r['end']>549 and r['veto']<2 for r in armrows if r['p']['ramp'])
    assert all(r['latch']<.01 for r in locked if r['p']['feedback'] and r['p'].get('length',300)>=10)
    assert all(r['latch']>.9 for r in locked if r['p'].get('length')==2)
    rows=old+m+x+ret+q
    starts=[read('start-132-0-14'),read('start-132-8-14')]
    assert starts[0]['held_V']<.1 and starts[0]['peak_pre_V']<2
    mains={}
    for mode in ['start','installed']:
        mains[mode]={}
        for line in [108,132,198,242]:
            name=f'{mode}-{line}'+('-10-14' if mode=='start' else '')
            r=read(name)
            assert r['case']['line']==line and r['case']['end']==14 and r['net_sha256']==r['trial_sha256']
            assert r['limits_met'] and min(r['held_V'],r['normal_permit_V'])>.99
            assert 266<r['pre_end_V']<268 and r['peak_pre_V']<285.424 and r['worst_sense_V']<2.
            mains[mode][str(line)]={k:r[k] for k in ('pre_end_V','peak_pre_V','worst_sense_V','aux_loss','main_loss')}
    assert starts[1]['held_V']>.99 and 266<starts[1]['pre_end_V']<268
    hot=group(m,'guard')
    peak=group(m,'rail')
    active=[r for r in hot if r['index']<60]
    saved=[f for f in a.E.glob('*.json') if f.name!='summary.json']+list(a.HERE.glob('*.py'))
    return dict(hardware_verified=False,runs=len(rows)+len(armrows)+len(locked)+10,
        counts=[len(z) for z in (old,m,x,ret,q,armrows,locked)]+[10],
        maximum_initial_error_V=max(abs(r['first_V']-r['params'].get('initial',285.424))for r in rows),
        worst_charge_error_C=max(abs(r['charge_error_C']) for r in rows),
        guard={str(n):max(last(r) for r in active if r['params']['monitor']==n) for n in (10,90)},
        maximum_guard_us=max(map(last,hot)),dark_gate_V=max(r['gate_V'][1] for r in group(m,'dark')),
        gate_loss_us=high(group(m,'float')+group(m,'weak'),'port_delay_us'),
        returned_during_arm=sum(r['latch']>.9 and not r['p']['feedback']for r in locked),
        voltage_trip_us=high(peak,'port_delay_us'),rise_peak_V=high(peak,'peak_V'),
        selected_slew_sense_V=max(r['veto'] for r in armrows if r['p']['ramp']==500),
        worst_power_W=high(m,'device_W'),peak_trip_V=high(m,'sense_max_V'),rail_J=high(peak,'device_J'),
        port=limits,mains=mains,budget=budget.calculate(),
        hashes={str(f.relative_to(a.HERE)):hashlib.sha256(f.read_bytes()).hexdigest()for f in sorted(saved)})
if __name__=='__main__':
    assert __debug__
    data=tests()
    if sys.argv[1:]==['--save']:(a.E/'summary.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    assert data==read('summary')
    print(json.dumps({k:v for k,v in data.items()if k not in ['mains','hashes','budget']},indent=1))
