"""Estimate the change in the 20 kHz fundamental of the differential bridge source.
Validate the approximation against the earlier F pulse runs. No direct K pulse result.
"""
from switching import *


def coefficient(t,x,khz):
    # Use exactly five final cycles. These span 94 or 106 complete carrier periods.
    duration=5/HZ
    count=int(round(duration*khz*1000))
    period=1.e-3/khz
    assert abs(duration-count*period)<1.e-12 and count in (94,106)
    omega=2*np.pi*HZ
    grid=STOP-duration+duration*np.arange(40960)/40960
    avg=abs(2*np.mean(np.interp(grid,t,x)*np.exp(-1j*omega*grid)))
    index=np.arange(int(np.ceil(STOP/period)))+.5
    centers=index*period
    centers=centers[(centers>=STOP-duration)&(centers<STOP)]
    assert len(centers)==count
    cmd=np.interp(centers,t,x)
    phasor=np.exp(-1j*omega*centers)
    width_p=period*(1+cmd/15)/2
    width_n=period-width_p
    a=np.sin(omega*width_p/2)-np.sin(omega*width_n/2)
    pulse=abs(60*np.sinc(HZ*EDGE)*np.sum(a*phasor)/(duration*omega))
    # Independent sum of the Fourier coefficients of each trapezoid edge.
    edge=0j
    for width,sign in ((width_p,1),(width_n,-1)):
        for shift,polarity in ((-width/2,1),(width/2,-1)):
            start,end=centers+shift-EDGE/2,centers+shift+EDGE/2
            integral=(np.exp(-1j*omega*start)-np.exp(-1j*omega*end))/(1j*omega)
            edge+=sign*polarity*(15/EDGE)*sum(integral)
    check=abs(2*edge/(1j*omega*duration))
    assert abs(check-pulse)<1.e-8 and 0.99<pulse/avg<1
    return dict(average_source_Vpk=float(avg),pulse_source_Vpk=float(pulse),
                ratio=float(pulse/avg),cycles=5,pulses=count,check_error_V=float(abs(check-pulse)))


def historical(member,case):
    filename=F.parent/f'drive-half-all-{member+1}-pulse.json'
    j=read(filename)
    control=j['data']
    khz=SIDES[case]
    assert control['model']==case and control['khz']==khz and control['step_ns']==10
    assert control['fixture']==source(member)[1]['fixture']
    stem=MODEL/f't05-f/half-all/board-pulses/half-all-{case}-{member+1}'
    path=stem.parent/f'result-{stem.name}-{khz}-10.json'
    assert j['cache_record_sha']==sha(path)
    trace=stem.with_suffix('.npz')
    assert sha(trace)==read(path)['reference']['trace']
    with np.load(trace,allow_pickle=False)as z:
        estimate=coefficient(z['t'],z['srcp']-z['srcn'],khz)
    rec=read(path)
    a=rec['average']['levels_Vpk']
    b=rec['pulse']['reading']['levels_Vpk']
    assert len(a)==len(b)==5 and abs((b[-1]-a[-1])-control['level_change_V'])<1.e-8
    diff=[y-estimate['ratio']*x for x,y in zip(a,b)]
    return dict(case=case,trace_sha256=sha(trace),average_Vpk=a,switched_Vpk=b,
                change_cycle18_V=b[-1]-a[-1],error_V=diff,**estimate)


def command(data,case,cg):
    bank=(1198.,cg)
    t,_=calibrate(data,case,bank)
    d=variant(fixture(data,case,'held',t,bank=bank),12500,'active')
    net=d.replace(AC,'Bpedal pedal 0 V=1.35*min(time*20000/2,1)*sin(2*pi*20000*time)')
    a,_=split(net)
    t,w=run(a,1/(HZ*1200),('srcp','srcn'))
    est=coefficient(t,w['srcp']-w['srcn'],SIDES[case])
    return dict(case=case,Cg_pF=cg,deck=fingerprint(net),**est)


def calculate():
    data=board()
    controls=[historical(m,case)for m,case in enumerate(ENDPOINTS)]
    print('F',[(q['ratio'],min(q['error_V']),max(q['error_V']))for q in controls],flush=True)
    rows=[]
    for cg in (783,781,780):
        for case in ENDPOINTS:
            r=command(data,case,cg)
            print(case,cg,r['ratio'],flush=True)
            rows.append(r)
    paths=[Path(__file__),HERE/'switching.py',HERE/'loaded.py',MAIN,REVERB,F,bind.OUT]
    paths.extend(F.parent/f'drive-half-all-{i}-pulse.json'for i in (1,2))
    return dict(report(paths),method='Fundamental ratio only. K switched receiver unverified.',
                controls=controls,rows=rows)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--check'],['--save'])
    store('differential',calculate())

