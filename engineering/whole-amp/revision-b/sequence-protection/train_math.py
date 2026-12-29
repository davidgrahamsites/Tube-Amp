"""Use the full 1 ms reference extension and retain the missing-tail sensitivity."""
from warm import np,ph
import warm
import observe as o
import floor
import reduced_drive as pilot

STEP=o.RATE//1000
EXTRA=STEP
assert STEP==EXTRA==32

def endpoints(width,period,tail_us=0):
    assert isinstance(width,int)and 0<width<=100 and tail_us in (0,40)
    marks=[]
    split=period*STEP
    for shift in (0.,.5):
        tick=np.arange(split)+shift
        nominal=width*STEP
        begin=int(np.count_nonzero(tick<nominal+(tail_us-40)*STEP/1000))
        until=int(np.count_nonzero(tick<nominal+tail_us*STEP/1000))
        assert begin<until
        recovery=split-until
        last=recovery+EXTRA-ph.SKEW
        assert until<=ph.win.inhibit.MAX_WIDTH and min(last,recovery)>=ph.win.inhibit.MIN_RECOVERY
        marks.append(dict(shift_samples=shift,fall_start=begin,width=until,recovery=recovery,
           recovery_from_fall_start=split-begin,last_recovery=last))
    return marks

def meter(grid,stim,ref,line,period):
    prior=o.records()[line,period]
    hz=prior['frequency_Hz']
    split=period*STEP
    unknown=o.data(grid,stim,ref,period,hz,prior,EXTRA)
    channels=[]
    for phase,(t,v,r)in enumerate(ph.s.adc_samples(grid,stim,ref)):
        assert len(t)==o.K+3*split+EXTRA
        err,masks,*_=list(ph.masks(r))[-1]
        assert err==.01
        for half,m in enumerate(masks):
            assert np.array_equal(m[ph.SKEW:-ph.SKEW],ph.offline.assign(r,err)[half][1])
            channels.append((phase,half,v,m))
    assert len(channels)==4
    resolved={}
    for k in ph.LABELS:
        gain=prior['options'][k]['gain']
        tests=[]
        for ch in channels:
            q=floor.channel(ch,gain)
            tests.append(dict(phase=ch[0],half=ch[1],**o.check(q,split,hz)))
        r=o.combined(tests)
        r['gain']=gain
        r['event_max_A']=max(r['openings_A'][:3])
        r['extra_reference_opening_A']=r['openings_A'][3]
        for a,b in zip(unknown[k]['openings_A'][:3],r['openings_A'][:3],strict=True):
            assert abs(a-b)<1.e-10
        for kind in ('direct','replay'):
            assert all(r[kind][name]<=unknown[k][kind][name]+1.e-10 for name in o.LIMITS)
        resolved[k]=r
    result=dict(measured_reference=resolved,end_unknown=unknown)
    if line==220:
        # The short control has no extra samples. Repeat with exactly its end
        # time and its terminal masks before taking credit for the extension.
        cut=-round(EXTRA/o.RATE/ph.s.STEP)
        same=o.data(grid[:cut],stim[:cut],ref[:cut],period,hz,prior,0)
        for k in ph.LABELS:
            for metric in ('openings_A','fixed_A','slow_A','fast_A'):
                assert np.max(np.abs(np.subtract(same[k][metric],unknown[k][metric])))<1.e-10
        result['equal_end']=same
    return result

def audio(t,v,start,ms):
    # Integer cycles at 1 kHz. Compare two uniform Fourier grids on the same
    # piecewise-linear solution. Check AC power by direct integration.
    assert ms==int(ms)and ms>0
    seconds=ms/1000
    a=round(start,6)
    b=round(a+seconds,6)
    x,y=pilot.heat.window(t,v,a,b)
    dc=np.trapezoid(y,x)/seconds
    ac=(sum_of_squares(x,y)/seconds-dc**2)/8
    def fft(points):
        volts=np.interp(a+np.arange(points*ms)/(1000*points),x,y)
        return np.abs(np.fft.rfft(volts)[ms:ms*10+1:ms])**2*2/(8*len(volts)**2)
    h=fft(512)
    delta=abs(h[0]-fft(256)[0])
    assert len(h)==10 and h[0]>5 and delta<.01 and ac>=h[0]-.01
    return dict(start_s=a,width_ms=ms,ac_W=float(ac),fundamental_W=float(h[0]),grid_delta_W=float(delta),
                THD2_10_percent=float(100*np.sqrt(h[1:].sum()/h[0])))

def sum_of_squares(x,y):
    return np.sum(pilot.heat.integral(x,y),dtype=np.float64)

def speaker(t,v,schedule,width,period):
    windows=[warm.output(t,v,a)for a,b in pilot.windows(.3+.003*period)]
    assert len(windows)==1+3*(period//100)
    for row in windows:
        other=audio(t,v,row['start_s'],100)
        assert all(abs(other[k]-value)<1.e-9 for k,value in row.items())
    cycles=[]
    for i,a in enumerate(schedule):
        command=audio(t,v,a,width)
        quiet=audio(t,v,a+width/1000,period-width)
        cycles.append(dict(event=command,recovery=quiet,mean_fundamental_W=
            (width*command['fundamental_W']+(period-width)*quiet['fundamental_W'])/period))
    return dict(windows_100ms=windows,events=cycles,pre=windows[0],
                mean_100ms_fundamental_W=sum(q['fundamental_W']for q in windows[1:])/(len(windows)-1),
                mean_100ms_ac_W=sum(q['ac_W']for q in windows[1:])/(len(windows)-1))

def check():
    t=np.arange(0,1.50101,.000002)
    tone=20*np.sin(2000*np.pi*t)+.2*np.cos(4000*np.pi*t)+.4
    for ms in (20,100,300,380):
        result=audio(t,tone,.3,ms)
        assert abs(result['fundamental_W']-25)<.001 and abs(result['THD2_10_percent']-1)<.001
        assert abs(result['ac_W']-25.0025)<.001
    for width in (20,100):endpoints(width,400)
    assert [q['width']for q in endpoints(99,800,40)]==[3170,3169]
    return True
