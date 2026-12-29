"""Check the legacy electrical slots, Alpha ends, and proposed command harness."""
import csv
import json
from hashlib import sha256
from itertools import permutations
from pot_ends import ALPHA,LUGS,PANEL,EXPECTED,SHAFT,ends
from pinlist import HERE,R,E,M,read,POTS

W=R.parent
PANEL_FILES=[W/'mechanical'/'fit-register.json',W.parent/'panel-harness'/'harness-schedule.csv',
            POTS,M/'panel-control-offers.json',E/'main-packages.json',E/'wire-map.json',
            E/'panel-turns.json',W/'expression-control'/'panel-knob-home-test.html',
            R/'signal'/'panel_turns.py',R/'signal'/'front.py',R/'signal'/'postamp.py',
            HERE/'pot_ends.py',HERE/'panel_check.py']


def table(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))


def check_panel():
    plate=read(PANEL_FILES[0])['control_panel_study']
    formerly={k['pot']:k for k in table(PANEL_FILES[1])}
    sizes=read(PANEL_FILES[3])
    sample=sizes['panel_reverb_sample']
    connections=read(E/'wire-map.json')['interfaces']
    main={p['ref']:p['pins'] for p in read(E/'main-packages.json')['parts']}
    assert main['R150']=={'1':'PRES_STOP','2':'PRES_TOP'} and main['JM043']=={'1':'PRES_TOP'}
    assert main['C21']=={'1':'NFB_NODE','2':'PRES_STOP'}
    assert main['R6']=={'1':'CL_BASS_BOTTOM','2':'GND'}
    assert sample['electrical']['nominal_resistance_ohm']==10000
    assert sample['electrical']['taper']=='linear B'
    assert '47 kΩ' in PANEL_FILES[7].read_text() and 'AIN3' in PANEL_FILES[7].read_text()
    raw={(q['pot'],int(q['terminal'])):q for q in table(POTS)}
    assert len(raw)==30 and len(formerly)==10
    assert {q['reference'] for q in plate['controls']}==set(formerly)==set(LUGS)
    offers={k:s['part'].removeprefix('Alpha ') for s in sizes['rows'][:3] for k in s['references'].split(', ')}
    assert len(offers)==9
    offers['RV602']=sample['manufacturer_part_number']
    assert offers['RV602']=='RV24AF-10-15R1-B10K-3LA'
    rows=[]
    attempts={}
    for obj in plate['controls']:
        k=obj['reference']
        old=formerly[k]
        assert obj['pot_candidate_mpn']==old['pot_candidate_mpn']
        cmd=k=='RV602'
        if cmd:
            assert 'A100K' in old['pot_candidate_mpn']
            assert [raw[k,t]['net'] for t in range(1,4)]==['WET_TOP','WET_W','GND']
            slots=PANEL
            kind='External PH3'
        else:
            assert offers[k]==old['pot_candidate_mpn']
            actual=connections[k]
            assert actual['type']=='MF4' and actual['contacts'][3]=='-'
            slots=actual['contacts'][:3]
            assert actual['far_ends'][:3]==ends(k,slots)
            kind='Main MF4'
        ends(k,slots)
        for n,(lug,net) in enumerate(zip(LUGS[k],slots,strict=True),1):
            prior=raw[k,n]
            assert str(n)==prior['cavity'] and prior['net']==old['proposed_cavity'+str(n)]
            assert cmd or net==prior['net']
            rows.append(dict(control=k,function=obj['label'],part=offers[k],plug=kind,
                slot=n,alpha_lug=lug,track=SHAFT[lug],current_net=net,original_net=prior['net'],
                preserve_circuit=not cmd,keep_slot_as_lug=lug==n,
                planned_length_mm=None,measured_length_mm=None))
        equivalent=[]
        for swap in permutations((1,2,3)):
            nets=tuple(slots[swap.index(i)] for i in (1,2,3))
            if nets==EXPECTED[k]:equivalent.append(swap)
        attempts[k]=dict(valid_order=LUGS[k],same_electrical_nets=equivalent,
                         electrically_wrong=6-len(equivalent))
        assert (3,2,1) not in equivalent or k not in ('RV7','RV602')
        assert tuple(reversed(LUGS[k])) not in equivalent
    assert len(rows)==30 and sum(r['preserve_circuit'] for r in rows)==27
    assert sum(not r['keep_slot_as_lug'] for r in rows)==16
    assert sum(a['electrically_wrong'] for a in attempts.values())==46
    return rows,attempts


def response():
    rows=read(E/'panel-turns.json')['rows']
    checks={}
    for i,test in enumerate([5000,82,1000,1000,5000,82,700,1000],1):
        group=[r for r in rows if r['ref']=='RV'+str(i)]
        assert [r['clockwise_electrical_fraction'] for r in group]==[0,.25,.5,.75,1]
        values=[r['send_dB'][str(test)] for r in group]
        assert values[-1]>values[0]
        checks['RV'+str(i)]=dict(freq_Hz=test,send_dB=values,change_dB=values[-1]-values[0])
    # Presence is after the loop. These are endpoint resistances, not speaker gain.
    assert '25000*(1-pres)' in (R/'signal'/'postamp.py').read_text()
    checks['RV9']=dict(C21_leg_ohm=[12000+max(1,25000*(1-u)) for u in (0,.25,.5,.75,1)])
    loads=[]
    for track in (8000,10000,12000):
        curve=[]
        for x in (0,.25,.5,.75,1):
            bottom=track*x*47000/(track*x+47000)
            curve.append(5*(bottom/(bottom+track*(1-x))))
        assert curve[0]==0 and abs(curve[-1]-5)<1e-12 and sorted(curve)==curve
        loads.append(dict(track_ohm=track,loaded_V=curve))
    checks['RV602']=dict(wiper_47k_to_return=loads)
    return checks


def write():
    rows,attempts=check_panel()
    result=dict(scope='Bench proposal. Keep reader harness separate from the three board count. Check shaft-side end stops in both directions. The positions are circuit slots, not proof of a physical view.',
        board_adopted=False,hardware_verified=False,orders_approved=0,manufacturer_view=ALPHA,
        external_reader=dict(header='B3B-PH-K-S(LF)(SN)',housing='PHR-3',contact='SPH-002T-P0.5S',
                             order=PANEL,board='Separate wet reader only',release=False),
        sources={str(p.relative_to(W.parent)):sha256(p.read_bytes()).hexdigest() for p in PANEL_FILES},
        contacts=rows,swaps=attempts,response=response())
    with (E/'panel-ends.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (E/'panel-ends.json').write_text(json.dumps(result,indent=1,ensure_ascii=False,allow_nan=False)+'\n')
    print('30 contacts, 27 Main slots retained, 3 reader slots changed, 16 corrected Main lug ends')
    print('60 permutations, 46 wrong, 10 required and four common-net duplicates')


if __name__=='__main__':write()
