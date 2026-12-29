"""Rebuild decks and classify feed cutoff independently of channel and voltage."""
import hashlib,json,sys
from reserve import D,E,build
from replay import jobs

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(k):return json.loads((E/(k+'.json')).read_text())
def results():
    rows=sorted(read('lane-0')+read('lane-1'),key=lambda r:r['index'])
    assert len(rows)==40
    for i,((tag,p),r) in enumerate(zip(jobs(),rows,strict=True)):
        assert r['index']==i and p==r['case'] and tag==r['group']
        assert r['deck']==hashlib.sha256(build(p).encode()).hexdigest()
        assert abs(r['first_V']-p['v'])<.001 and abs(r['balance_C'])<5e-9
        assert abs(r['end_s']-.001*p.get('ms',.55))<1e-10
        assert r['step_s']<=p.get('ns',100)*1e-9+1e-12
    states=sorted(read('state-0')+read('state-1'),key=lambda r:r['index'])
    limits={'lat':(.99,1.01),'hold':(.99,1.01),'r4hold':(-.01,1.01),'control':(10,11.1),
            'r4secondary':(-.01,1.01),'vgs3':(-.1,11.1),'vgs4':(-.1,11.1),'drv4':(-.01,11.1),
            'neg':(-11.1,-5.1),'negb':(-11.1,-5.1),'r4read_ref':(-1,20),'r4input3':(-.01,3),'r4ref3':(2.5,2.6)}
    for r,state in zip(rows,states,strict=True):
        assert state['deck']==r['deck'] and state['index']==r['index']
        p=r['case']
        b=state['bounds_V']
        for name,(lo,hi)in limits.items():
            start,mn,mx=b[name]
            assert lo<=mn<=start<=mx<=hi,(name,mn,mx)
        for n in ('screen','supply','aftercut'):
            start,mn,mx=b[n]
            assert -.01<=mn<=start<=mx<=p.get('bus',550)+.1
            target=50e-6*4*1.82e6*1.01 if p.get('boot')else p.get('bus',550)
            assert abs(start-target)<.02
        if p.get('boot'):assert b['r4hold'][0]<.01 and abs(b['vgs4'][0])<.01
        else:assert b['r4hold'][0]>.99 and b['vgs4'][0]>8
    faults=rows[:36]
    timely=lambda r,k:r[k] is not None and 0<=r[k]<=150
    missed=lambda k:[r['index']for r in faults if not timely(r,k)]
    failed=missed('port_us')
    high=[r['index']for r in faults if r['peak_V']>=300]
    assert failed==[7,8,18,28,30,31,32,33,34] and missed('channel_us')==failed[1:] and high==[32]
    assert all(r['latch_V']>.95 and r['supply_end_V']>549 for r in rows[36:])
    assert all((abs(r['port150_A'])<100e-6)==timely(r,'port_us')for r in faults)
    assert rows[30]['datum_us']is None and rows[7]['tail_A']>120e-6
    print('port',failed,'channel',missed('channel_us'),'high',high)
    for i in (0,10,20):
        assert abs(rows[i]['port_us']-rows[i+1]['port_us'])<.2
        assert rows[i]['oc_us']<100.1
    assert rows[30]['ov_us'] and rows[30]['port_us']+100-rows[30]['ov_us']<150
    assert rows[34]['oc_us']is None and rows[35]['port_us']<150
    def bound(k,group):return max(abs(r[k])for r in group)
    accepted=[r for r in faults if timely(r,'port_us')]
    fast=[r for r in faults if r['group']in('through','fine','weak','blind','slow','reverse')]
    summary=dict(hardware_verified=False,simulations=len(rows),faults=len(faults),port_misses=failed,
        channel_misses=missed('channel_us'),high_rail=high,fast_port_us=bound('port_us',fast),
        accepted_port_us=bound('port_us',accepted),accepted_tail_A=bound('tail_A',accepted),
        accepted_peak_V=bound('peak_V',accepted),accepted_power_W=bound('power_W',accepted),
        accepted_energy_J=bound('pulse_J',accepted),accepted_ds_V=bound('ds_V',accepted),
        accepted_peak_A=bound('max_port_A',accepted),max_kcl_C=bound('balance_C',rows),
        start_error_V=max(abs(r['first_V']-r['case']['v'])for r in rows),
        voltage_to_port_us=rows[30]['port_us']+100-rows[30]['ov_us'])
    summary['state_checks']=len(states)
    summary['range_V']={k:[min(s['bounds_V'][k][1]for s in states),max(s['bounds_V'][k][2]for s in states)]for k in states[0]['bounds_V']}
    summary['sha256']={str(f.relative_to(D.parent)):sha(f) for f in
        [*sorted(D.glob('*.py')),*sorted(E.glob('lane-*.json')),*sorted(E.glob('state-*.json')),*[D.parent/k for k in ('arm.py','auxiliary.py','return_path.py','paired.py')]]}
    return summary
if __name__=='__main__':
    records=results()
    if sys.argv[1:]==['--record']:(E/'summary.json').write_text(json.dumps(records,indent=2,allow_nan=False)+'\n')
    assert records==read('summary')
    print({k:v for k,v in records.items()if k!='sha256'})
