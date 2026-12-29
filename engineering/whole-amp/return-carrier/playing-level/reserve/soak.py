"""Hold the fitted return under a continuous 20 kHz averaged bridge command."""
from fit import *
# Resistance is a study input, distinct from the signed Main board.
def retune(tag,case):
    target= 'joint' if tag=='joint' else 'prior'
    trim,net=deck(board(),case,BANKS[target])
    fixed={'moved':6800.,'limited':6190.,'span':6040.}.get(tag,5760.)
    wiper=trim-(fixed-5760)
    assert 110.6<wiper<4359.4
    direction=1 if case=='heavier' else -1
    old=5760*(1+direction*.0006)+trim*(1+direction*.006)
    new=fixed*(1+direction*.0006)+wiper*(1+direction*.006)
    assert 'RLOW1 invlow 0 '+format(old,'.14g') in net
    assert abs((fixed+wiper)-(5760+trim))<1.e-9
    return dict(tag=tag,fixed_ohm=fixed,trim_ohm=wiper,thermal_RLOW1=new,bank=BANKS[target]),sw.replace(net,'RLOW1',new)
def soak(tag,case,n,cycles):
    cfg,raw=retune(tag,case)
    net=raw.replace(AC,'Bpedal pedal 0 V=1.35*min(time*20000/2,1)*sin(2*pi*20000*time)')
    dt=1/(HZ*n)
    stop=cycles/HZ
    sp.logs.clear();sp.load(net)
    try:
        sp.cmd('option itl4=300 method=gear')
        sp.cmd('save v(pedal) v(fx_return) v(srcp) v(srcn)')
        sp.cmd(f'tran {dt:.12g} {stop:.12g} 0 {dt:.12g}')
        t=np.array(sp.vector('time'))
        assert abs(t[-1]-stop)<1.e-10 and min(np.diff(t))>0 and max(np.diff(t))<=dt*1.0001,(t[-1],sp.logs[-6:])
        x,y,p,q=[np.array(sp.vector('v('+node+')')) for node in ('pedal','fx_return','srcp','srcn')]
        assert np.isfinite(x+y+p+q).all()
        room=7.5-float(np.max(abs(p-q)))/2
        assert room>0
    finally:
        sp.cmd('destroy all');sp.cmd('remcirc')
    grid=np.arange(8192)/8192
    values=[]
    for i in range(14,cycles+1):
        window=(i-1+grid)/HZ
        left=int(np.searchsorted(t,window[0]))-1
        right=int(np.searchsorted(t,window[-1]))+1
        def peak(a):
            b=np.interp(window,t[left:right],a[left:right])
            return float(abs(2*np.fft.rfft(b-b.mean())[1]/len(grid)))
        assert abs(peak(x)-1.35)<7/n**2
        values.append(peak(y))
    lo,hi=LIMITS['20000']
    m=[min(x-lo,hi-x)for x in values]
    return dict(**cfg,case=case,steps=n,cycles=cycles,stop_s=float(t[-1]),points=len(t),deck=fingerprint(net),bridge_room_V=room,
        first=14,levels_Vpk=values,minimum_margin_V=min(m),at_cycle=m.index(min(m))+14,
        first_outside=next((i for i,v in enumerate(m,14) if v<0),None),change_V=values[-1]-values[4])
if __name__=='__main__':
    tag,case,n,c=sys.argv[1:5]
    done=Event();Thread(target=monitor,args=(done,),daemon=True).start()
    try:doc=soak(tag,case,int(n),int(c))
    finally:done.set()
    write('-'.join(['soak',tag,case,n,c]),doc)
    print(tag,case,n,doc['minimum_margin_V'],doc['at_cycle'],doc['change_V'])
