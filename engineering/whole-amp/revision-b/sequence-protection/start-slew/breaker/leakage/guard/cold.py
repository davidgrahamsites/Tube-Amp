"""Use the prior complete mains model. Save both current detector signals."""
from circuit import feed,startup501,patch,E,insert,a,sys
import json,numpy as np
sp=feed.sp
base=startup501.deck
def run(v,r,p):
    def cold(raw,slow,r,full):
        # Increase Newton iterations at main switch turn-on without changing the components.
        text=insert(base(raw,slow,r,full),p,True)
        line='.options method=gear maxord=2 reltol=.0002 abstol=1n'
        numerical=p.get('method',0)
        alt=['.options method=gear maxord=2 reltol=.0001 abstol=1n itl4=200 vntol=1e-6',
             line+' itl4=450',line.replace('.0002','.00015')+' itl4=350',line.replace('.0002','.00008')+' itl4=500',
             line.replace('.0002','.00018')+' itl4=400 vntol=2u',
             line+' itl4=600 vntol=5u gmin=2e-12',
             line.replace('.0002','.00012')+' itl4=300 vntol=3u',
             line+' itl4=400 gmin=1e-10 vntol=5u',
             line+' itl4=400 trtol=2',
             line.replace('.0002','.00009')+' itl4=450 gmin=1e-11',
             line+' itl4=500 trtol=1 gmin=1e-10',
             line.replace('.0002','.00016')+' itl4=600',
             line+' itl4=450',line.replace('.0002','.0001')+' itl4=500']
        return a.swap(text,line,alt[numerical])
    notes={}
    cmd=sp.cmd
    analyze=startup501.mains.startup.analyze
    def save(line):
        if line.startswith('save i(va)'):line+=' v(delta) v(lag) v(clean)'+(' v(set1) v(set0) v(sinkmid)' if p.get('device') else '')
        return cmd(line)
    def check(out,start,stop,hz):
        analyze(out,start,stop,hz)
        t=np.asarray(sp.vector('time'))
        def v(n):return np.asarray(sp.vector('v('+n+')'))
        delta=v('delta')
        if p.get('device'):i=v('set1')/p.get('rs',4653 if p.get('hot')else 4747)
        else:
            maximum=p.get('sat',.001 if p.get('hot') else .0003)
            i=maximum*np.tanh(v('port')/(maximum*p.get('slope',9000 if p.get('hot') else 11000)))
        notes.update(run_sense={str(x):max(v('r4read_ref')[t>x]) for x in (7.1,7.25,7.5,8,9,10)},peak_clean=max(v('clean')),config=p,edge_max_V=max(delta),edge_time_s=t[delta.argmax()],
                     post_edge_V=max(delta[t>7.05]),sink_A=i[-1],sink_max_V=max(v('port')))
    coupled=startup501.mains.coupled
    original=coupled.run
    def resolution(job):
        if p.get('method',0)>=11:
            job=dict(job,step={11:40e-6,12:35e-6,13:25e-6}[p['method']])
        return original(job)
    with patch.object(coupled,'run',resolution),patch.object(startup501,'deck',cold),patch.object(sp,'cmd',save),patch.object(startup501.mains.startup,'analyze',check):
        res=startup501.run(v,r,2)
    return dict(res,**notes)

if __name__=='__main__':
    line,r=map(int,sys.argv[1:3])
    p=json.loads(sys.argv[3])
    res=run(line,r,p)
    print(line,r,{k:res.get(k)for k in ['limits_met','pre_end_V','third_held_V','third_sense_V','edge_max_V','edge_time_s','post_edge_V','sink_A','main_loss','sink_max_V']},flush=True)
    if '--save' in sys.argv:(E/f'cold-{line}-{r}.json').write_text(json.dumps(res,indent=1,allow_nan=False)+'\n')
