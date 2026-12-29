"""Apply the established 1.35 V peak test. Keep the 1 kHz trim fixed."""
from loaded import *
NODES_ALL=(*NODES,'srcp','srcn','legp','legn','fp','fn','k_eq_out','k_eqmid','k_linp','k_linn')


def one(net,hz,n,amp):
    tone=f'Bpedal pedal 0 V={amp}*min(time*{hz}/2,1)*sin(2*pi*{hz}*time)'
    assert net.count(AC)==1
    net=net.replace(AC,tone)
    step=1/(hz*n)
    sp.logs.clear()
    sp.load(net)
    try:
        sp.cmd('option itl4=300 method=gear')
        sp.cmd('save '+' '.join(f'v({k})' for k in NODES_ALL))
        sp.cmd(f'tran {step:.12g} {18/hz:.12g} 0 {step:.12g}')
        t=np.array(sp.vector('time'))
        assert abs(t[-1]-18/hz)<1.e-10 and np.min(np.diff(t))>0 and max(np.diff(t))<=step*1.0001,sp.logs[-6:]
        u=np.array([sp.vector('v('+k+')') for k in NODES_ALL])
        assert np.isfinite(u).all()
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    grid=(17+np.arange(8192)/8192)/hz
    w={k:np.interp(grid,t,x)for k,x in zip(NODES_ALL,u)}
    w['tank_A']=(w['driver']-w['drivecap'])/220
    for s in 'pn':
        key='Rbridge'+s
        r,=[float(line.split()[-1]) for line in net.splitlines()if line.startswith(key+' ')]
        w['leg_'+s+'_A']=(w['src'+s]-w['leg'+s])/r
    w['wind']=w['fp']-w['fn']
    w['bridge']=w['srcp']-w['srcn']
    w['diff']=w['k_linp']-w['k_linn']
    peak={}
    for k,a in w.items():
        y=2*np.fft.rfft(a-a.mean())/len(a)
        peak[k]=dict(fund=float(abs(y[1])),low=float(min(a)),high=float(max(a)),h2_10=float(np.linalg.norm(y[2:11])))
    assert abs(peak['pedal']['fund']-amp)<6/n**2
    assert abs(peak['low']['high'])<15 and abs(peak['low']['low'])<15
    assert abs(peak['k_eqmid']['high']-7.5)<.02 and abs(peak['k_eqmid']['low']-7.5)<.02
    ampout=peak['fx_return']['fund']
    assert abs(ampout-2*abs(np.mean(w['fx_return']*np.exp(-2j*np.pi*grid*hz))))<1.e-8
    lim=LIMITS.get(str(hz)) if amp==1.35 else None
    return dict(Hz=hz,steps=n,source_Vpk=amp,deck=fingerprint(net),values=peak,
                limits=lim,margin_V=min(ampout-lim[0],lim[1]-ampout) if lim else None,
                bridge_rail_room_V=float(7.5-max(abs(w['bridge']))/2),points=len(t))


def run():
    a=board()
    cases=[]
    for label in ('nominal',*ENDPOINTS):
        t,v=calibrate(a,label)
        net=variant(fixture(a,label,'held',t),12500,'active')
        for f,n,amp in [(1000,600,.1),(1000,600,1.35),(20000,600,1.35),(20000,1200,1.35)]:
            row=one(net,f,n,amp)
            print(label,f,amp,n,row['values']['fx_return']['fund'],row['margin_V'],row['bridge_rail_room_V'],flush=True)
            cases.append(dict(case=label,trim_ohm=t,**row))
    return dict(report([Path(__file__),HERE/'loaded.py',MAIN,REVERB,F,bind.OUT]),rows=cases)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--check'],['--save'])
    store('strong',run())

