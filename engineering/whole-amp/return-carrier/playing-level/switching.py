"""Resample K at bridge centers. Apply pulse sources to the same downstream circuit."""
from loaded import *
BASE=WHOLE/'revision-b/driven'
HZ=20000
STOP=18/HZ
SIDES={'heavier':376,'lighter':424}
EDGE=4.e-9


def run(d,dt,nodes):
    sp.logs.clear()
    sp.load(d)
    try:
        sp.cmd('option itl4=300 method=gear')
        sp.cmd('save '+' '.join(f'v({k})' for k in nodes))
        sp.cmd(f'tran {dt:.12g} {STOP:.12g} 0 {dt:.12g}')
        t=np.array(sp.vector('time'))
        if t[-1]<STOP-1.e-10:
            failure=[x for x in sp.logs if 'Timestep too small' in x]
            assert len(failure)==1,failure
            return t,dict(incomplete=failure[0])
        assert abs(t[-1]-STOP)<1.e-10 and np.min(np.diff(t))>0 and max(np.diff(t))<=dt*1.0001,sp.logs[-6:]
        w={k:np.array(sp.vector('v('+k+')'))for k in nodes}
        assert all(np.isfinite(v).all()for v in w.values())
        return t,w
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def split(d):
    # Ideal rails and ideal voltage sources decouple the analog and receiving circuits.
    start=d.index('* END MODEL PA340')+len('* END MODEL PA340')
    end=d.index('Rbridgep ')
    section=d[start:end].splitlines()
    fixed=('RBLEED port ','VMON port ')
    analog=[x for x in section if not x.startswith(fixed)]
    options,=[x for x in d.splitlines()if x.startswith('.options method=gear ')]
    guesses=[x for x in d.splitlines()if x.startswith(('.nodeset v(xfilter.clamp)', '.nodeset v(k_LINP)'))]
    assert len(guesses)==2
    a='\n'.join(['K analog command',options,*analog,*guesses,'.end',''])
    kept=[x for x in section if x.startswith(('.include ','.temp ','VLV ','VNEG ',*fixed))]
    receiver=d[:start]+'\n'+'\n'.join(kept)+'\nPULSES\n'+d[end:]
    for g in guesses:receiver=receiver.replace(g+'\n','')
    assert 'k_LIN' not in receiver and 'VLV pos15 0 15' in receiver and 'fx_return' in receiver.lower()
    assert 'driver8' not in a and a.count('Bsrc')==2
    return a,receiver


def pulses(t,w,khz):
    # Use the same alignment and final partial pulse as revision-b/driven/aligned.py.
    period=.001/khz
    count=int(np.ceil(STOP/period-1.e-10))
    centers=period*(np.arange(count)+.5)
    sampling=centers-(centers>STOP)/HZ
    x=np.interp(sampling,t,w['srcp']-w['srcn'])
    initial=float(x[0])
    assert abs(initial)<.001 and max(abs(x))<15
    x[0]=0.
    lines=[]
    area=[]
    for suffix,sign in [('p',1),('n',-1)]:
        width=period*(1+sign*x/15)/2
        assert min(width)>EDGE and max(width)<period-EDGE
        u=centers-width/2
        v=centers+width/2
        times=np.column_stack([u-EDGE/2,u+EDGE/2,v-EDGE/2,v+EDGE/2])
        assert min(np.diff(times.ravel()))>0
        area.append((np.diff(times,axis=1)*[7.5,15.,7.5]).sum(axis=1)/period)
        lines.append(f'Vsrc{suffix} src{suffix} 0 PWL(0 0')
        for edge in times:
            lines.append('+ '+' '.join(f'{tx*1e6:.12f}u {v}'for tx,v in zip(edge,(0,15,15,0))))
        lines[-1]+=')'
    error=float(max(abs(area[0]-area[1]-x)))
    assert error<1.e-8
    return '\n'.join(lines),error,initial,x


def levels(t,y):
    out=[]
    for cycle in range(14,19):
        g=(cycle-1+np.arange(8192)/8192)/HZ
        sample=np.interp(g,t,y)
        phasor=2*np.fft.rfft(sample-sample.mean())/len(g)
        out.append(float(abs(phasor[1])))
    return out


def verify(case,cg,ns):
    data=board()
    khz=SIDES[case]
    bank=(1198,cg)
    trim,v=calibrate(data,case,bank)
    net=variant(fixture(data,case,'held',trim,bank=bank),12500,'active')
    d=net.replace(AC,'Bpedal pedal 0 V=1.35*min(time*20000/2,1)*sin(2*pi*20000*time)')
    a,receiver=split(d)
    print('switching.py',case,cg,khz,ns,'analog',flush=True)
    t,w=run(a,1/(HZ*1200),('srcp','srcn'))
    cards,error,initial,cmd=pulses(t,w,khz)
    wave=d.replace(next(x for x in d.splitlines()if x.startswith('Bsrcp ')),cards).replace(next(x for x in d.splitlines()if x.startswith('Bsrcn ')),'')
    sp.cmd('set ngbehavior=ps')
    wave=wave.replace('.options method=trap maxord=2','.options method=gear maxord=2 reltol=8e-5 chgtol=1e-13')
    print('switching.py',case,cg,khz,ns,'receiver',len(cmd),initial,flush=True)
    t,x=run(wave,ns*1e-9,('fx_return','srcp','srcn','legp','legn'))
    if 'incomplete' in x:
        return dict(report([Path(__file__),HERE/'loaded.py',MAIN,REVERB,F,bind.OUT]),
                reference=fingerprint(d),analog=fingerprint(a),receiver=fingerprint(wave),
                case=case,Cg_pF=cg,trim_ohm=trim,fit_Vrms=v,carrier_kHz=khz,step_ns=ns,
                initial_sample_V=initial,area_error_V=error,pulse_count=len(cmd),points=len(t),
                stop_s=float(t[-1]),required_s=STOP,completed=False,failure=x['incomplete'])
    volts=levels(t,x['fx_return'])
    lo,hi=LIMITS['20000']
    margin=[min(u-lo,hi-u)for u in volts]
    print('switching.py',case,cg,khz,ns,volts,min(margin),flush=True)
    return dict(report([Path(__file__),HERE/'loaded.py',MAIN,REVERB,F,bind.OUT,
                        BASE/'pulse.py',BASE/'aligned.py',WHOLE/'tools/check_return_pedal_pwm.py']),
                case=case,Cg_pF=cg,trim_ohm=trim,fit_Vrms=v,carrier_kHz=khz,step_ns=ns,
                reference=fingerprint(d),analog=fingerprint(a),receiver=fingerprint(wave),
                initial_sample_V=initial,area_error_V=error,pulse_count=len(cmd),points=len(t),
                peak_command_V=float(max(abs(cmd))),completed=True,cycles=[14,15,16,17,18],fund_Vpk=volts,margin_V=margin)


if __name__=='__main__':
    assert __debug__ and len(sys.argv)==5 and sys.argv[4]in ('--save','--check')
    name,cg,ns=sys.argv[1:4]
    assert name in SIDES and int(ns) in (10,20)
    store(f'switch-{name}-{cg}-{ns}',verify(name,float(cg),int(ns)))

