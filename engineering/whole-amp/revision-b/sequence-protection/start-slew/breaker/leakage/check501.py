"""Rebuild deck identities and retain failures, independent timings and component bounds."""
import sys,hashlib,json
from feed import D,E,build
import study,matrix501,replay501,slow,low,final501,limits501,replay_checked
def read(name):
    return json.loads((E/f'{name}.json').read_text())
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def rows(name,gen,lanes=1):
    data=[read(name)] if lanes==1 else [read(f'{name}-{i}')for i in range(lanes)]
    out=[]
    for i,(group,p) in enumerate(gen()):
        r=data[i%lanes][i//lanes]
        assert (r['group'],r['i'])==(group,i//lanes)
        attempt=r.get('attempts',1)
        assert len(r.get('rejected',[]))==attempt-1
        assert r['p']==list(replay_checked.options(p))[attempt-1]
        args=r['p']
        assert r['hash']==hashlib.sha256(build(args).encode()).hexdigest(),(name,i)
        assert abs(r['first_V']-args['v'])<.001 and 8<r['gate_max']<13 and r['samples']>1000
        assert r['step_s']<=args.get('step',100)*1.001e-9
        assert abs(r['end_s']-args.get('ms',.6)*.001)<1e-10
        assert abs(r['error_C'])<1e-9 and (r['lowest_V']>-15 or group=='kick')
        out.append(r)
    assert len(out)==sum(map(len,data))
    return out
def subset(rows,g):
    return [r for r in rows if r['group']==g]
def passed(r):
    return r['feed_us'] is not None and 0<=r['feed_us']<=150 and r['worst_uA']<100 and r['peak_V']<300 and r['lowest_V']>-2
def metrics(z):
    return dict(count=len(z),met=sum(map(passed,z)),feed_us=max((r['feed_us']or 0) for r in z),
        peak_V=max(r['peak_V'] for r in z),post_limit_uA=max(r['worst_uA']for r in z),
        min_aftercut_V=min(r['lowest_V']for r in z),tail_uA=max(abs(r['feed_tail_uA']) for r in z))
def summarize(r):
    return {g:metrics(subset(r,g)) for g in sorted({j['group']for j in r})}
def cold():
    out={}
    for ver in [1,2]:
        for line in [108,132,198,242]:
            for r in (60,75):
                key=f'{line}-{r}-{ver}'
                x=read('start-'+key)
                assert x['DCR_ohm']==r and x['case']['line']==line and x['case']['end']==14
                assert x['net_sha256']==x['trial_sha256'] and x['max_port_KCL_A']<2e-6
                assert x['limits_met'] and x['charge_screen'] and 266<x['pre_end_V']<268
                assert min(x['held_V'],x['normal_permit_V'],x['third_held_V'])>.99
                assert x['third_sense_V']<(1 if ver==2 else 2.18) and x['peak_before_arm']
                assert abs(x['winding_W']-x['rms_A']**2*r)<1e-10
                out[key]={k:x[k]for k in ['rms_A','winding_W','max_A','last_peak_A','above_150mA_s','peak_at_s',
                    'peak_to_ground_V','terminal_V','pre_end_V','third_sense_V','diodes_drop_V']}
    assert len(set(read('start-'+key)['net_sha256']for key in out))==len(out)
    return out
def results():
    p=rows('pilot',study.pilot)
    m=rows('matrix',matrix501.plan,2)
    s=rows('slow',slow.jobs)
    l=rows('low',low.cases)
    r=rows('replay',replay501.plan,2)
    f=rows('final',final501.plan,2)
    assert list(map(len,(p,m,s,l,r,f)))==[16,106,4,15,112,145]
    assert 0<100-p[0]['worst_uA']<.1 and p[1]['worst_uA']<98.5 and p[2]['worst_uA']<86
    assert min(j['lowest_V'] for j in subset(m,'kick'))<-330
    assert all(passed(j)for j in m if j['group'] not in ('kick','control'))
    assert sum(not passed(j) for j in subset(m,'control'))==9
    assert s[2]['feed_us']>14000 and s[2]['peak_V']<300 and s[3]['peak_V']>=300
    assert max(j['feed_us'] for j in l[-3:])-min(j['feed_us']for j in l[-3:])<.03
    assert all(passed(j)for j in subset(r,'archived')+subset(f,'archived'))
    assert all(passed(j)for j in subset(f,'weld'))
    assert [sum(not passed(j)for j in subset(f,g))for g in ['stress','no_voltage']]==[2,4]
    assert all(passed(j)for j in subset(f,'no_voltage') if j['p']['bus']==320)
    assert len(subset(f,'archived'))==84 and 51<metrics(subset(f,'archived'))['post_limit_uA']<51.274
    compare={}
    for delay in (10,60,80,90):
        compare[str(delay)]=metrics([j for j in subset(f,'archived') if j['p']['delay']==delay])
    a=limits501.calculate()
    assert a['charge'][-1]['live_fault_V']<300<a['old_gates']['live_fault_V']
    allrows=p+m+s+l+r+f
    required={(stage,i%2,i//2) for stage,batch in (('replay',r),('final',f))
              for i,row in enumerate(batch) if row.get('attempts',1)>1}
    checks=read('retries')
    assert len(checks)==len(required)
    for c in checks:
        required.remove((c['run'],c['side'],c['index']))
        v=c['envelope']
        assert min(v[n][0] for n in ('supply','screen','aftercut'))>545
        assert 8<v['reserve_drive'][0]<=v['reserve_drive'][1]<12.5
        assert v['control'][0]>8 and v['lat'][0]>.95
    assert not required
    starts=cold()
    files=list(D.glob('*.py'))+[x for x in E.glob('*.json') if x.name!='summary.json']
    files+=[D.parent/x for x in ['auxiliary.py','measure.py','qualify.py','paired.py','installed.py','return_path.py','mains.py','budget.py','reserve/reserve.py','evidence/qualify.json']]
    return dict(hardware_verified=False,short_runs=len(allrows),startups=len(starts),
        prior_feed_misses=sum(x['port_us'] is None or x['port_us']>250 for x in json.loads((D.parent/'evidence/qualify.json').read_text())),
        archived_final=compare,first=metrics([f[1]]),groups={name:summarize(z)for name,z in zip(('pilot','matrix','slow','low','replay','final'),(p,m,s,l,r,f))},
        peak_charge_error_C=max(abs(j['error_C']) for j in allrows),first_error_V=max(abs(j['first_V']-j['p']['v'])for j in allrows),
        repeat_count=sum(j.get('attempts',1)-1 for j in allrows),limits=a,starts=starts,
        sha256={str(x.relative_to(D.parent)):digest(x)for x in sorted(files)})
if __name__=='__main__':
    assert __debug__
    data=results()
    if sys.argv[1:]==['--save']:(E/'summary.json').write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
    assert data==read('summary')
    print(data['short_runs'],data['startups'],data['groups']['final'],data['repeat_count'])
