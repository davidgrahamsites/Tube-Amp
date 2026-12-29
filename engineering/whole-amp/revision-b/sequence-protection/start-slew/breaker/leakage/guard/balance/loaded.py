"""Resolve warm pulse sensitivity using the regulator and customer load. No simulated short."""
import sys,json,hashlib
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[4]/'program'))
import regulator as reg
sp=reg.series.p.sp
E=HERE/'evidence'

def source(bus,index=0,failed='none',profile='nominal',period=40):
    row=next(s for s in reg.BEFORE['rows'] if s['profile']==profile and not s['cold'] and
       s['pass_fault']==failed and s['sensitivity_index']==index and s['detector']=='intact_strong')
    setup=reg.configuration(63333)
    assert setup['profiles']['nominal']['rset']==232
    d,_,_,_=reg.build(dict(row,raw_V=bus,cutoff_ohm=80),setup)
    assert 'Rcut RAW IN 80' in d
    d=d.replace('Rcut RAW IN 80',f"""Bres RAW head I=V(RAW,head)/(105-(105-105*.3/105.3)*V(act))
Cp RAW head 80p
Vact act 0 PULSE(1 0 47.5u 300n 300n 18.5u {period}u)
Vprobe testwin 0 PULSE(0 1 54u 50n 50n 5u {period}u)
Vidle retwin 0 PULSE(0 1 73u 50n 50n 5u {period}u)
Vpass head start 0
Rcheck start sent 25.2
Rpath sent IN 54.8
Rret IN 0 435600
Isink IN 0 1m
Raux1 OUT 0 1186200
Raux2 OUT 0 1186200
Raux3 OUT 0 1186200
Eread view 0 start sent 1
Rfront view filt 1k
Cfront filt 0 1n
Vsample sel 0 PULSE(1 0 44u 50n 50n 17u {period}u)
Eisolate memin 0 filt 0 1
Bmem memin sampled I=V(memin,sampled)*(1n+.01*V(sel))
Rhold sampled 0 1G
Chold sampled 0 1n""")
    assert 'V(act)' in d
    return d.replace("\n.end\n","\n.options method=gear maxord=2 itl1=500 itl4=300 reltol=.0002 abstol=1n vntol=1u\n.end\n")
def run(v,i=0,f='none',level='nominal',ns=80,period=40):
    d=source(v,i,f,level,period)
    if ns==50:d=d.replace("reltol=.0002","reltol=.0001 gmin=1e-11")
    if ns==25:d=d.replace("reltol=.0002","reltol=.0003 itl2=500 trtol=4")
    sp.load(d)
    try:
        nodes='raw head out regin testwin retwin sampled filt'
        sp.cmd('save i(vpass) '+' '.join('v('+x+')' for x in nodes.split()))
        sp.cmd(f'tran {ns}n 200u 0 {ns}n')
        t=np.asarray(sp.vector('time'))
        assert t.size>1800 and abs(t[-1]-200e-6)<1e-10,sp.logs[-3:]
        def x(n):return np.asarray(sp.vector('v('+n+')'))
        on=x('testwin')>.5
        off=x('retwin')>.5
        cur=np.asarray(sp.vector('i(vpass)'))
        sig=x('sampled')-x('filt')
        branch=x('raw')-x('head')
        return dict(bus=v,failed=f,corner=i,profile=level,ns=ns,period=period,sha=hashlib.sha256(d.encode()).hexdigest(),
          n=len(t),peak=max(sig[on]),minimum=min(sig[on]),idle=max(branch[off]),active=min(branch[on]),
          front_min=min(x('filt')),front_max=max(x('filt')),max_A=max(cur),min_A=min(cur),
          ripple=np.ptp(x('out')),reg_min=min(x('regin')-x('out')),out=min(x('out')),max_step=max(np.diff(t)))
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
def check(r):
    return (r['peak']<.021 and r['front_max']<.64 and r['front_min']>.20 and
            r['idle']<.15 and r['active']>.35 and r['reg_min']>3 and 253<r['out']<280)
def batch(lane):
    configs=[(b,i,'none')for i in range(5) for b in (320,352,380,442,550,300)]
    configs.extend((b,0,f)for b in (320,352,442,550)for f in ('q1_short','q2_short'))
    configs.extend((b,0,'none','nominal',40,p)for b in (352,442)for p in (39,40,41))
    import multiprocessing as mp
    ctx=mp.get_context("fork")
    out=[]
    for n,args in enumerate(configs):
        if n%3!=lane:continue
        for opt in (80,50,25):
            parent,child=ctx.Pipe()
            def timed():
                try:
                    v=run(*args) if len(args)>4 else run(*args,ns=opt)
                    child.send(v)
                except Exception as error:child.send(str(error)[:145])
            pr=ctx.Process(target=timed)
            pr.start()
            r=parent.recv() if parent.poll(5) else "Timeout. No evidence."
            if pr.is_alive():pr.terminate()
            pr.join()
            if isinstance(r,dict):
                print(n,check(r),r['peak'],r['front_max'],r['reg_min'],flush=True)
                out.append(dict(id=n,**r));break
            if opt==25:print("abort",n,r,flush=True);out.append(dict(id=n,error=r))
    path=E/f'loaded-{lane}.json'
    if '--save' in sys.argv:path.write_text(json.dumps(out,allow_nan=False,indent=1)+'\n')
    assert json.loads(path.read_text())==out
if __name__=='__main__':batch(int(sys.argv[1]))
