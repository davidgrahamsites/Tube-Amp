"""Select two trial totals from prior margins. Keep the loaded 1 kHz calibration."""
from basis import *
from unittest.mock import patch
from threading import Thread,Event
BANKS={'prior':CONTROL,'joint':(1198.,779.4),'pulse':(1198.,778.35)}
def prepare(label):
    tag,case=label.split('-')
    khz=sw.SIDES[case]
    bank=BANKS[tag]
    trim,net=deck(board(),case,bank)
    net=net.replace(AC,'Bpedal pedal 0 V=1.35*min(time*20000/2,1)*sin(2*pi*20000*time)')
    analog,receiver=sw.split(net)
    t,w=sw.run(analog,1/(HZ*1200),('srcp','srcn'))
    cards,error,initial,cmd=sw.pulses(t,w,khz)
    assert error<1.e-8 and len(cmd)==(339 if khz==376 else 382)
    wave=net.replace(next(x for x in net.splitlines() if x.startswith('Bsrcp ')),cards).replace(next(x for x in net.splitlines() if x.startswith('Bsrcn ')),'')
    wave=wave.replace('.options method=trap maxord=2','.options method=gear maxord=2 reltol=8e-5 chgtol=1e-13')
    assert wave.count('Vsrcp srcp 0 PWL')==wave.count('Vsrcn srcn 0 PWL')==1
    if tag=='prior':
        suffix='H-10-low' if case=='heavier' else 'L-10'
        orig=read(R/'evidence'/('full'+suffix+'.json'))
        assert orig['receiver']==fingerprint(wave) and orig['cards']==sha256(cards.encode()).hexdigest()
    return wave,dict(label=label,receiver=fingerprint(wave),analog=fingerprint(analog),cards=sha256(cards.encode()).hexdigest(),
        pulses=len(cmd),area_error_V=error,carrier_kHz=khz,trim_ohm=trim,case=case,bank_pF=bank[1],split=False,
        input_Cf_pF=bank[0],average_deck=fingerprint(net))
def monitor(done):
    while not done.wait(8):
        record=[x for x in sp.logs[-7:] if 'Reference value' in x]
        if record:print(record[-1].strip(),flush=True)
if __name__=='__main__':
    assert __debug__ and len(sys.argv)==5
    tag,case,step=sys.argv[1:4]
    assert case in CASES and tag in BANKS
    name=tag+'-'+case
    ref=2 if case=='heavier' else 3
    done=Event()
    Thread(target=monitor,args=(done,),daemon=True).start()
    try:
        with patch.object(recovered,'prepare',prepare):
            result=recovered.calculate(name,int(step),ref)
    finally:
        done.set()
    write(name+'-'+step,result)
    print(name,step,'ns',min(result['margin_V']),flush=True)
