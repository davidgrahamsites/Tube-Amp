"""Compare every frozen board feature with its development schematic. Read no board into an editor."""
from collections import Counter
import json
from sources import REV,DESIGN,sha

RECORDS=REV/'evidence'
PAIRS={'Main':'main','PowerControl':'power','Reverb':'reverb'}


def compare(board,tag,old):
    native=DESIGN/f'Renegade_{board}.kicad_pcb'
    assert sha(native)==old['sha'],board
    issue=RECORDS/(tag+'-schematic.json')
    items=RECORDS/(tag+'-packages.json')
    drawing=json.loads(issue.read_text())
    parts=json.loads(items.read_text())
    assert sha(issue)==parts['issue_hash'],board
    for k,digest in drawing['files'].items():
        assert sha(REV/'cad'/tag/k)==digest,k
    changes=drawing['details']['edited']
    before={v['ref']:dict(value=v['value'],package=v['footprint'],pins={}) for v in old['members']}
    raw=Counter()
    for pad in old['pads']:
        pins=before[pad['ref']]['pins']
        raw[(pad['ref'],pad['pin'])]+=1
        assert pad['pin'] not in pins or pins[pad['pin']]==pad['net'],pad
        pins[pad['pin']]=pad['net']
    after={v['ref']:{k:v[k] for k in ('value','package','pins')} for v in parts['parts']}
    assert len(before)==len(old['members']) and len(after)==drawing['observed']['components']
    assert sum(raw.values())==len(old['pads'])
    counts=Counter()
    contacts=Counter()
    entries=[]
    for r in sorted(set(before)|set(after)):
        a,b=before.get(r),after.get(r)
        action=('only on drawing' if a is None else 'retired' if b is None else
                'unchanged fields and pins' if a==b else 'changed')
        counts[action]+=1
        note=changes.get(r,{})
        if a!=b:assert note.get('reasons'),(board,r,'no reason')
        if note:
            end=note['new']
            assert b==(dict(value=end['value'],package=end['footprint'],pins=end['pins']) if end else None),(board,r,end,b)
        start=a['pins'] if a else {}
        finish=b['pins'] if b else {}
        pins={}
        for k in sorted(set(start)|set(finish)):
            step=('added' if k not in start else 'removed' if k not in finish else
                  'same' if start[k]==finish[k] else 'changed')
            contacts[step]+=1
            pins[k]=dict(board_pads=raw[r,k],board=start.get(k),study=finish.get(k),action=step)
        entries.append(dict(ref=r,action=action,board_value=a and a['value'],study_value=b and b['value'],
            board_package=a and a['package'],study_package=b and b['package'],pins=pins,
            reasons=note.get('reasons',[])))
    assert counts['only on drawing']+len(before)-counts['retired']==len(after)
    assert sum(contacts.values())-contacts['added']==len(raw)
    assert sum(contacts.values())-contacts['removed']==drawing['observed']['pins']
    raw_steps=Counter()
    for r in entries:
        for p in r['pins'].values():
            if p['board_pads']:raw_steps[p['action']]+=p['board_pads']
    assert sum(raw_steps.values())==len(old['pads'])
    prior={k for k in old['no_board_location'] if k not in after}
    assert not prior-set(changes)
    assert all(changes[k]['new'] is None for k in prior)
    assert not prior&set(before)
    return dict(board_sha256=old['sha'],schematic_sha256=sha(issue),packages_sha256=sha(items),
        schematic_only_retired=sorted(prior),board_sites=len(before),board_pads=len(old['pads']),
        drawing_parts=len(after),drawing_pins=drawing['observed']['pins'],sheets=drawing['observed']['sheets'],
        opens=len([1 for p in after.values() for n in p['pins'].values() if not n]),
        unassigned=len([1 for p in after.values() if not p['package']]),
        values_changed=sum(1 for r in set(after)&set(before) if before[r]['value']!=after[r]['value']),
        packages_changed=sum(1 for r in set(after)&set(before) if before[r]['package']!=after[r]['package']),
        sites=counts,pins=contacts,physical_pads=raw_steps,distinct_board_pins=len(raw),entries=entries)


def run():
    identity=RECORDS/'pin-identity.json'
    old=json.loads(identity.read_text())['boards']
    new={b:compare(b,t,old[b]) for b,t in PAIRS.items()}
    assert sum(d['board_sites'] for d in new.values())==326
    assert sum(d['board_pads'] for d in new.values())==680
    for b,q in new.items():print(b,q['sites'],q['pins'],q['physical_pads'],q['values_changed'],q['packages_changed'],q['opens'])
    record=dict(hardware_verified=False,pcb_authorized=False,identity_sha256=sha(identity),
        rule='Compare the exact saved board net and contact number. Empty string means intentionally open. Null means absent. Group pads only by identical reference and contact number after confirming the same net. Record each physical count. Compare value and package text. Do not infer interchangeability from a text match. Counts of old drawing-only deletions exclude actual board positions.',
        boards=new)
    (RECORDS/'drawing-changes.json').write_text(json.dumps(record,ensure_ascii=False,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':run()
