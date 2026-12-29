"""Compare native part and pin identity. Make each unconnected position and name change explicit."""
from collections import Counter
from pathlib import Path
import sys
import json
from sources import ROOT, REV, DESIGN, SOURCE, REVIEW, sha

# The old whole amplifier used automatically assigned names. Do not accept similar spellings in general.
NAMES={'FX_RETURN':'PA_RETURN_TO_MIX','Net-(C601-Pad2)':'IN_AC','Net-(U10A--)':'SEND_BUF',
     'Net-(C602-Pad2)':'SEND_TOP','Net-(C603-Pad1)':'DRIVE_CAP','Net-(U11A-+)':'REC_IN',
     'Net-(C605-Pad1)':'REC_OUT','Net-(U11A--)':'REC_FB','Net-(C607-Pad1)':'OUT_AC',
     'Net-(D603-K)':'WET_AC','Net-(D601-A)':'SEND_IN','/07c_reverb_output/WET_Z_JOIN':'WET_Z_JOIN',
     'Net-(K3-Pad4)':'WET_MUTE','Net-(U10B--)':'DRV_FB','Net-(R604-Pad1)':'DRIVER',
     'Net-(U11B--)':'WET_BUF','Net-(U12A--)':'SUM','Net-(U12B--)':'OUT_FB','Net-(R615-Pad1)':'OUT_BUF',
     'Net-(U10B-+)':'SEND_W'}
EMPTY={'Main':{('U901','1'),('U901','5'),('U901','8'),('JM036','3')},
       'Reverb':{('JR4','4'),('JR5','3'),('K3','8'),('K3','9')},'PowerControl':set()}
SPARE={('JR4','4'),('JR5','3')}
FIELDS={'JR1':'1766770','JR4':'430450402','JR5':'1766783','R601':'1.37M'}


def data(folder,name):
    return json.loads((folder/(name+'.json')).read_text())


def check(folder,board):
    record=data(folder,'copper')[board]
    drawing='Assembly' if board=='Reverb' else board
    src=data(folder,drawing)
    frozen=json.loads((REVIEW/'evidence/native.json').read_text())
    assert record['board_sha256']==sha(DESIGN/f'Renegade_{board}.kicad_pcb')
    assert src['summary']['components']==frozen['schematics'][SOURCE[drawing].stem]['component_count']
    a=src['parts']
    members=[]
    traces=[]
    substitutions=[]
    for ref,part in sorted(record['features'].items()):
        assert ref in a or (ref.startswith('H') and not part['pads'] and 'MountingHole' in part['footprint'])
        source=a.get(ref)
        if source is None:
            members.append(dict(ref=ref,value=part['value'],footprint=part['footprint'],category='mechanical'))
            continue
        if source['value']!=part['value']:
            assert board=='Reverb' and FIELDS[ref]==part['value']
            substitutions.append(dict(ref=ref,field='value',prior=source['value'],board=part['value']))
        if source['footprint']!=part['footprint']:
            assert board=='Reverb'
            substitutions.append(dict(ref=ref,field='footprint',prior=source['footprint'],board=part['footprint']))
        members.append(dict(ref=ref,value=part['value'],footprint=part['footprint'],category='device',origin=source['page']))
        seen={}
        for pad in part['pads']:
            pin,net=pad['n'],pad['net']
            old=source['pins'].get(pin)
            if net=='':
                assert (ref,pin) in EMPTY[board]
                assert (board=='Reverb' and (ref,pin) in SPARE and old is None) or (old or '').startswith('unconnected-')
                rule='spare' if old is None else 'no connection'
            elif old==net:
                rule='identical'
            elif board=='Reverb' and NAMES.get(old)==net:
                rule='renamed'
            else:
                raise ValueError((board,ref,pin,old,net))
            if pin in seen:assert seen[pin]==net
            seen[pin]=net
            traces.append(dict(ref=ref,pin=pin,old=old,net=net,rule=rule))
        assert set(source['pins'])<=set(seen),(board,ref)
    assert {(r['ref'],r['pin']) for r in traces if not r['net']}==EMPTY[board]
    existing={r['ref'] for r in members}
    missing=sorted(set(a)-existing) if board!='Reverb' else []
    status=Counter(z['rule'] for z in traces)
    print(board,len(members),len(traces),status,len(substitutions),len(missing))
    return dict(drawing=drawing,sha=record['board_sha256'],members=members,pads=traces,counts=status,
                fields=substitutions,no_board_location=missing)


def run(folder):
    src=json.loads((REVIEW/'evidence/native.json').read_text())
    for k,digest in src['inputs'].items():
        assert sha(ROOT/k)==digest,k
    boards={k:check(folder,k) for k in ('Main','PowerControl','Reverb')}
    assert len(boards['Main']['no_board_location'])==51
    assert len(boards['Reverb']['fields'])==24
    assert len(set(NAMES.values()))==len(NAMES)==20
    assert {e['old'] for e in boards['Reverb']['pads'] if e['rule']=='renamed'}==set(NAMES)
    result=dict(hardware_verified=False,scope='Match frozen Main and PowerControl to their schematic hierarchies. Match only the 51 electrical Reverb locations to the original 600R-1 whole amplifier. Report every raw difference before accepting an explicit name change or unused position. Board comparison does not authorize assembly.',
        original_schematic_counts={k:data(folder,k)['summary'] for k in SOURCE},
        u901_source='https://www.ti.com/lit/ds/symlink/opa134.pdf',aliases=NAMES,boards=boards)
    (REV/'evidence/pin-identity.json').write_text(json.dumps(result,ensure_ascii=False,indent=1)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
