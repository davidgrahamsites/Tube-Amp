"""Regenerate the four stopped inputs before changing the transformer equations."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
import switching as sw
from switching import np,read,sha256,fingerprint,sp,STOP,HZ,LIMITS
from transformer import reciprocal
OUT=ROOT/'evidence'
CASES={'783':('heavier',783,False),'781':('heavier',781,False),
       '780H':('heavier',780,True),'780L':('lighter',780,True),
       'fullH':('heavier',780,False),'fullL':('lighter',780,False)}

def reference(label):
    case,cg,split=CASES[label]
    return sw.E/('split/'+case+'.json' if cg==780 else f'switch-{case}-{cg}-10.json')

def prepare(label):
    case,cg,split=CASES[label]
    khz=sw.SIDES[case]
    bank=(1198.,float(cg))
    data=sw.board()
    trim,level=sw.calibrate(data,case,bank)
    net=sw.variant(sw.fixture(data,case,'held',trim,bank=bank),12500,'active')
    net=net.replace(sw.AC,'Bpedal pedal 0 V=1.35*min(time*20000/2,1)*sin(2*pi*20000*time)')
    analog,receiver=sw.split(net)
    old=read(reference(label))
    assert old['reference']==fingerprint(net) and old['analog']==fingerprint(analog)
    assert old['trim_ohm']==trim and abs(level-old['fit_Vrms'])<1.e-10
    t,w=sw.run(analog,1/(HZ*1200),('srcp','srcn'))
    cards,error,initial,cmd=sw.pulses(t,w,khz)
    assert error<1.e-8 and old['pulse_count']==len(cmd)
    if split:
        wave=receiver.replace('PULSES',cards)
    else:
        wave=net.replace(next(x for x in net.splitlines() if x.startswith('Bsrcp ')),cards).replace(next(x for x in net.splitlines() if x.startswith('Bsrcn ')),'')
    wave=wave.replace('.options method=trap maxord=2','.options method=gear maxord=2 reltol=8e-5 chgtol=1e-13')
    if not label.startswith('full'):assert old['receiver']==fingerprint(wave)
    card_hash=sha256(cards.encode()).hexdigest()
    if cg==780:assert card_hash==old['cards_sha256']
    return wave,dict(label=label,receiver=fingerprint(wave),analog=fingerprint(analog),cards=card_hash,
        pulses=len(cmd),area_error_V=error,carrier_kHz=khz,trim_ohm=trim,case=case,bank_pF=cg,split=split)
