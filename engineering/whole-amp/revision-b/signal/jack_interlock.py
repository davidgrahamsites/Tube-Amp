"""J4. Compare the same charge path with and without advance bridge mute.

The bridge legs disconnect together. A delay or disagreement in the actual
bridge still needs its own qualification. These signals do not drive hardware.
"""
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json
import sys
import jack_preset as test
from jack_preset import event,rm

# Input event, mV, bridge mute, resistance including contact, pC, nA, step in us.
TESTS=(
    ("burst",1350,True,330,0,0,1),
    ("burst",1350,False,330,0,0,1),
    ("insert",0,True,330,0,0,1),
    ("insert",10,True,330,0,0,1),
    ("insert",-10,True,330,0,0,1),
    ("insert",10,True,334.55,-100,-10,1),
    ("insert",-10,True,334.55,100,10,1),
    ("burst",1350,True,330,0,0,.5),
    ("insert",-10,True,334.55,100,10,.5),
)


def edit(deck,old,new):
    assert deck.count(old)==1,old
    return deck.replace(old,new)


def make(base,case):
    kind,amplitude,muted,resistance,charge,leak,step=case
    orig=event.jack.build
    def edited(deck,mode,level,action):
        assert action=='insert' and mode=='hold receivers'
        return orig(deck,mode,level,kind)
    with patch.object(event.jack,'build',edited):
        deck=event.change(base,amplitude,30000,1000,True)
    if kind=='burst':
        # Delay by one whole cycle. Preserve the original phase.
        deck=edit(deck,'0 0 250u 0 350u 1 2300u 1 2350u 0',
            '0 0 1250u 0 1350u 1 3300u 1 3350u 0')
    else:
        for before,after in [('250.0u 1 251.0u','1250.0u 1 1251.0u'),
                             ('750.0u 0 751.0u','1750.0u 0 1751.0u')]:
            deck=edit(deck,before,after)
    if muted:
        deck=edit(deck,'Vmute419 mute419 0 0',
            'Vmute419 mute419 0 PWL(0 0 100u 0 700u 3.3 15m 3.3 15.6m 0)')
    # Start with the branch already on. Assume the output is open at 10.2 ms.
    # The transition itself still uses the 1 us model. Use a separate constant
    # leakage stress after opening, with the two polarities as adverse examples.
    deck=test.contact(deck,resistance,charge,10.2)
    deck=edit(deck,'Cset acin eqmid 20p',
        f'Cset acin eqmid 20p\nIleaktest eqmid acin PWL(0 0 10200u 0 10201u {leak}n)')
    return rm.replace(deck,'Clpfb',1470.e-12)


def run(folder):
    base,leg,rms,hashes=test.setup(folder)
    hashes[Path(__file__).name]=sha256(Path(__file__).read_bytes()).hexdigest()
    rows=[]
    fixtures=[(case,make(base,case)) for case in TESTS]
    for case,deck in fixtures:
        spec=dict(zip(('event','level_mV','bridge_mute','charge_ohm','injection_pC',
            'leakage_nA','step_us'),case,strict=True))
        spec['deck']=rm.fixture_hash(deck)
        key=sha256(json.dumps([spec,hashes],sort_keys=True).encode()).hexdigest()
        file=folder/('jack-interlock-'+key[:18]+'.json')
        if file.exists() and (row:=json.loads(file.read_text()))['key']==key:
            rows.append(row)
            continue
        print('case',case,flush=True)
        with patch.object(test,'SENSE',test.SENSE+('out419p','out419n','mute419')):
            values=test.record(deck,case[-1],case[3],10.2,30.,1.)
        row=dict(spec=spec,key=key,data=values)
        file.write_text(json.dumps(row,allow_nan=False))
        print('speaker',*(values[w]['signed_V'] for w in ('held','gap','release')),flush=True)
        rows.append(row)
    assert len(rows)==9
    report=dict(hardware_verified=False,release=False,scope='Shift the J4 event by 1 ms. Use a 5.5 V/ms bridge command, an ideal common disconnect, 1,470 and 820 pF, both receivers held from the start and the J4 charge path. No actual switching edge, rail, skew, mode delay, contact feedback or acoustic test.',
        leg_ohm=leg,original_Vrms=rms,hashes=hashes,rows=rows)
    (event.E/'jack-interlock.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    run(Path(sys.argv[1]))
