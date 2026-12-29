"""Require a true DC operating point and repeat after reducing the time step."""
import loaded as w
from loaded import sp,np,E,sys,json,hashlib
import multiprocessing as mp
def conditions():
    for i in range(5):
        for v in (320,352,380,442,550,300):yield v,i,'none',40
    for v in (320,352,442,550):
        for f in ('q1_short','q2_short'):yield v,0,f,40
    for v in (352,442):
        for period in (39,40,41):yield v,0,'none',period
def assemble(args,opt,static):
    v,i,f,period=args
    d=w.source(v,i,f,period=period)
    settings=['reltol=1e-6 abstol=10p vntol=10n bypass=0 gmin=1e-11','reltol=.00001 abstol=100p vntol=50n gmin=1e-10','reltol=.0001 abstol=1n vntol=1u bypass=0 trtol=5','reltol=.00015 abstol=1n vntol=2u gmin=1e-11','reltol=.00022 abstol=1n vntol=1u gmin=1e-10']
    if opt<5:d=d.replace("reltol=.0002 abstol=1n vntol=1u",settings[opt])
    if static:d=d.replace('47.5u 300n','5 300n')
    d=d.replace('44u 50n','4u 50n').replace('47.5u 300n','7.5u 300n').replace('54u 50n','14u 50n').replace('73u 50n','33u 50n')
    assert 'V(act)' in d and 'Eisolate memin' in d
    return d
def simulate(args,opt,static=False):
    d=assemble(args,opt,static)
    sp.load(d)
    ns=[50,80,40,60,65,80][opt]
    try:
        sp.cmd('save i(vpass) '+' '.join('v('+x+')' for x in 'raw head out regin adj testwin retwin sampled filt'.split()))
        sp.cmd(f'tran {ns}n 80u 0 {ns}n')
        t=np.asarray(sp.vector('time'))
        assert t.size>950 and abs(t[-1]-80e-6)<1e-10,sp.logs[-2:]
        def x(n):return np.asarray(sp.vector('v('+n+')'))
        on=x('testwin')>.5
        off=x('retwin')>.5
        sig=x('sampled')-x('filt')
        branch=x('raw')-x('head')
        diff=x('regin')-x('out')
        ref=1000*(1.25-x('out')+x('adj'))
        limit=diff-3
        return dict(n=len(t),opt=opt,args=args,static=static,sha=hashlib.sha256(d.encode()).hexdigest(),
          peak=max(sig[on]),minimum=min(sig[on]),idle=max(branch[off]),active=min(branch[on]),
          front_min=min(x('filt')),front_max=max(x('filt')),prior=x('filt')[0],reg0=diff[0],
          limit_margin_A=min(limit-ref),initial_margin_A=limit[0]-ref[0],initial_ref_A=ref[0],
          headroom=min((.035*x('sampled')-sig)[on]),ripple=np.ptp(x('out')),reg_min=min(diff),out=min(x('out')),max_step=max(np.diff(t)))
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
def check(r):
    return w.check(r) and r['headroom']>0 and r['limit_margin_A']>0
def single(pipe,args,opt,static):
    try:pipe.send(simulate(args,opt,static))
    except Exception as e:pipe.send(str(e)[:150])
def batch(lane):
    ctx=mp.get_context('fork')
    out=[]
    for n,args in enumerate(conditions()):
        if n%4!=lane:continue
        errors=[]
        for opt in (0,1,2,3,4,5):
            p,c=ctx.Pipe()
            worker=ctx.Process(target=single,args=(c,args,opt,False))
            worker.start()
            r=p.recv() if p.poll(6) else 'numerical run exceeded six seconds'
            if worker.is_alive():worker.terminate()
            worker.join()
            if isinstance(r,dict):
                # Reject only on pre-excitation DC conditions. Retain every rejected result.
                if r['initial_margin_A']>0 and .005<r['initial_ref_A']<.03:
                    out.append(dict(id=n,errors=errors,**r))
                    print(n,opt,check(r),r['peak'],r['headroom'],r['front_max'],r['limit_margin_A'],flush=True)
                    break
            errors.append(r)
        else:
            out.append(dict(id=n,errors=errors));print('abort',n,flush=True)
    path=E/f'settled-{lane}.json'
    if '--save' in sys.argv:path.write_text(json.dumps(out,allow_nan=False,indent=1)+'\n')
    if len(sys.argv)>1:print('done',lane,flush=True)
if __name__=='__main__':batch(int(sys.argv[1]))
