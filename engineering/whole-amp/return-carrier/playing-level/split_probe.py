"""Drive the isolated receiver with the exact two pulse cards. Preserve prior K attempts."""
from switching import *


def calculate(case):
    khz=SIDES[case]
    bank=(1198.,780.)
    data=board()
    trim,level=calibrate(data,case,bank)
    raw=variant(fixture(data,case,'held',trim,bank=bank),12500,'active')
    net=raw.replace(AC,'Bpedal pedal 0 V=1.35*min(time*20000/2,1)*sin(2*pi*20000*time)')
    base,=[x for x in read(E/'margin.json')['rows']if x['case']==case]
    assert base['deck']==fingerprint(net) and base['trim_ohm']==trim
    analog,receiver=split(net)
    t,w=run(analog,1/(HZ*1200),('srcp','srcn'))
    assert t[-1]>=STOP-1.e-10
    cards,error,initial,cmd=pulses(t,w,khz)
    assert receiver.count('PULSES')==1 and cards.count('Vsrc')==2
    # Keep the charge tolerances, waveform, rail sources, and numerical mode of the previous K test.
    wave=receiver.replace('PULSES',cards)
    wave=wave.replace('.options method=trap maxord=2','.options method=gear maxord=2 reltol=8e-5 chgtol=1e-13')
    assert all(k in wave for k in ('VLV pos15 0 15','VNEG neg15 0 -15','RMUTE wetmute 0 1000000000000',
        'R616 OUT_BUF OUT_AC 560.0','Vsrcp srcp 0 PWL','Vsrcn srcn 0 PWL'))
    assert all(k not in wave for k in ('XLOW ','Xmid ','Xfilter ','Bpedal ','Bsrcp ','Bsrcn ','k_LINP'))
    assert wave.count(cards)==1 and net[net.index('Rbridgep '):net.index('X13A ')] in wave
    print('split_probe.py',case,khz,len(cmd),'pulses',flush=True)
    sp.cmd('set ngbehavior=ps')
    t,y=run(wave,1.e-8,('fx_return','srcp','srcn','legp','legn'))
    paths=[Path(__file__),HERE/'switching.py',HERE/'loaded.py',E/'margin.json',MAIN,REVERB,F,bind.OUT]
    result=dict(report(paths),case=case,Cg_pF=780,trim_ohm=trim,fit_Vrms=level,carrier_kHz=khz,
        step_ns=10,reference=base['deck'],analog=fingerprint(analog),receiver=fingerprint(wave),
        cards_sha256=sha256(cards.encode()).hexdigest(),initial_sample_V=initial,area_error_V=error,
        pulse_count=len(cmd),points=len(t),stop_s=float(t[-1]),required_s=STOP,completed='incomplete'not in y)
    if 'incomplete'in y:
        print('Incomplete',y['incomplete'],flush=True)
        return dict(result,failure=y['incomplete'])
    out=levels(t,y['fx_return'])
    lo,hi=LIMITS['20000']
    print('Complete',out,flush=True)
    return dict(result,cycles=[14,15,16,17,18],fund_Vpk=out,margin_V=[min(v-lo,hi-v)for v in out])


if __name__=='__main__':
    assert __debug__ and len(sys.argv)==3 and sys.argv[1]in SIDES and sys.argv[2]in ('--save','--check')
    store('split/'+sys.argv[1],calculate(sys.argv[1]))

