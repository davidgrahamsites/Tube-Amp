"""Reconcile native positions by board and designator. Exclude alternative trial packages."""
import csv
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
import json
import re
import sys

from native_checks import OUT,WHOLE,PCB
CURRENT=WHOLE.parent/'component-selection'/'current-build'


def records(name):
    with (CURRENT/name).open(encoding='utf-8-sig') as stream:
        return list(csv.DictReader(stream))


def find_items():
    items={}
    loose=[]
    for row in records('buy-list.csv'):
        stage=row['stage']
        if stage not in ('board','imports','do_not_fit','holds'):
            continue
        for group in row['references'].split(' / '):
            board,refs=group.split(' ',1)
            if board=='EL34':
                loose.append(group)
                continue
            for ref in refs.split(', '):
                key=board,ref
                if key in items:
                    raise ValueError('Duplicate position '+str(key))
                items[key]=(stage,row['part'])
    return items,loose


def main(geometry):
    geo=json.loads(geometry.read_text())
    source=records('current-parts.csv')
    rows={(r['board'],r['reference']):r for r in source}
    items,loose=find_items()
    check='three-board-purchase-position-counts.json'
    prior=json.loads((CURRENT/check).read_text())
    info=dict(board_sha256={},source_sha256={name:sha256((CURRENT/name).read_bytes()).hexdigest()
              for name in ('buy-list.csv','current-parts.csv',check)},raw_rows=len(source),
              locations=dict(Counter(r['present_on'] for r in source)),socket_group=loose,
              by_board={},recorded_part_differences=[],unrecorded_native_part=[],physical=False)
    for board,data in geo.items():
        digest=sha256((PCB/('Renegade_'+board+'.kicad_pcb')).read_bytes()).hexdigest()
        assert digest==data['board_sha256']
        info['board_sha256'][board]=digest
        groups=defaultdict(list)
        for ref,f in sorted(data['features'].items()):
            key=board,ref
            row=rows[key]
            assert row['board_value']==f['value'] and row['footprint']==f['footprint'],key
            if re.fullmatch('H[0-9]+',ref):
                state='mount'
            elif ref.startswith('J') and len(f['pads'])==1:
                state='wire_land'
            elif key==('PowerControl','D209'):
                state='reserved'
            else:
                stage,mpn=items.pop(key)
                state='listed' if stage in ('board','imports') else stage
                if state=='listed':
                    assert mpn and mpn==row['current_part'],(key,mpn,row['current_part'])
                    recorded=row['board_part'] or row['schematic_part']
                    if not recorded:
                        info['unrecorded_native_part'].append(' '.join(key))
                    elif mpn!=recorded:
                        info['recorded_part_differences'].append(dict(board=board,ref=ref,
                              field='board_part' if row['board_part'] else 'schematic_part',
                              recorded=recorded,selected=mpn,board_value=f['value']))
            groups[state].append(ref)
        expected=prior['by_board'][board]
        assert set(groups['holds'])==set(expected['remaining_open_references'])
        assert set(groups['do_not_fit'])=={m['reference'] for m in expected['excluded_from_Mable_build_by_decision']}
        assert len(groups['listed'])==expected['counts']['listed_in_board_order']
        info['by_board'][board]=dict(sites=len(data['features']),count={k:len(v) for k,v in groups.items()},refs=groups)
    assert not items,items
    order_part_numbers={r['part'] for r in records('buy-list.csv')}
    info['flyback_trial']={mpn:{'proposed_quantity':qty,'exact_entry_in_buy_list':mpn in order_part_numbers}
                           for mpn,qty in [('CRCW1210820RFKEA',4),('SMBJ16A',1),('MMBT5551LT1G',1)]}
    info['flyback_trial_scope']='Literal part-number comparison only. R215 is a separate node. A purchased driver does not supply the series flyback resistors or the TVS.'
    counts=sum((Counter(b['count']) for b in info['by_board'].values()),Counter())
    assert sum(counts.values())==sum(b['sites'] for b in info['by_board'].values())
    info['totals']=dict(counts)
    info['limits']='A listed site has one matching selection in the parts register. Site count is not order quantity, physical fit, a complete build BOM, or agreement with all trial circuits.'
    (OUT/'parts.json').write_text(json.dumps(info,indent=2,ensure_ascii=False)+'\n')
    print(info['totals'],info['locations'])
    print('Recorded differences',len(info['recorded_part_differences']),'no recorded part',len(info['unrecorded_native_part']))


if __name__=='__main__':
    main(Path(sys.argv[1]))
