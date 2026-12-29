"""Join the saved board register to the isolated development decisions. Export zero approved quantities."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import csv
import json
import os
from decisions import changes,load,path_to_source,R,M,BASE

OUT=R/'evidence'
REVIEW=R.parent/'design-review'/'evidence'/'parts.json'


def csv_rows(file):
    with file.open(encoding='utf-8-sig') as s:return list(csv.DictReader(s))


def digest(f):return sha256(f.read_bytes()).hexdigest()


def link(record):
    path=path_to_source(record)
    if isinstance(path,str):return path
    return os.path.relpath(path,R)+('#'+record.split('#')[1] if '#' in record else '')


def inventory():
    basis=json.loads(REVIEW.read_text())
    report=json.loads((M/'three-board-purchase-position-counts.json').read_text())
    positions=csv_rows(M/'current-parts.csv')
    table={(row['board'],row['reference']):row for row in positions if row['present_on'] in ('Board','Board and schematic')}
    assert len(table)==326 and len(positions)==424
    status={(b,ref):flag for b,d in basis['by_board'].items() for flag,items in d['refs'].items() for ref in items}
    assert set(status)==set(table) and Counter(status.values())==basis['totals']
    omissions={(b,x['reference']):x for b,d in report['by_board'].items() for x in d['excluded_from_Mable_build_by_decision']}
    assert len(omissions)==19
    edits=changes()
    open_positions={(b,ref) for b,d in report['by_board'].items() for ref in d['remaining_open_references']}
    assert {k for k,v in status.items() if v=='holds'}==open_positions and len(open_positions)==30
    assert open_positions<=edits.keys() and edits.keys()<=table.keys()
    rating={}
    for group in json.loads((M/'purchase-ratings.json').read_text()):
        for part in group['parts']:
            if part in rating:raise ValueError(part)
            rating[part]=group['rating'].replace('aluminium','aluminum'),group['source']
    conflicts={(q['board'],q['ref']):q for q in basis['recorded_part_differences']}
    assert len(conflicts)==7 and conflicts.keys()<=edits.keys()
    missing=[]
    output=[]
    for key,pos in sorted(table.items()):
        board,ref=key
        state=status[key]
        current=pos['current_part']
        recorded=pos['board_part'] or pos['schematic_part']
        identity='consistent'
        if key in conflicts:
            c=conflicts[key]
            assert current==c['selected'] and pos[c['field']]==c['recorded']
            identity='conflict'
        elif state=='listed' and not recorded:
            missing.append(' '.join(key))
            identity='missing'
        elif state=='listed' and current!=recorded:
            raise ValueError(('Unexpected difference',key,current,recorded))
        elif state!='listed':identity='outside list'
        if key in edits:
            edit=edits[key]
            assert state in ('listed','holds')
            action='leave empty' if ref in ('C505','R506','R507','D205','D206','D207') else 'split' if ref=='C8' else 'trial'
            comment=edit['check']
            target=edit['part']
            limits=edit['ratings']
            record=edit['source']
        elif state in ('holds','listed'):
            assert current and state=='listed'
            target=current
            action='review selection'
            limits,record=rating.get(current,('Verify the individual voltage, power and temperature limits.','current-parts.csv'))
            comment='Check the exact package, pinout, rating and installed clearance against the development drawing.'
        else:
            target=limits=''
            record='three-board-purchase-position-counts.json'
            if key in omissions:
                action='omit'
                comment=omissions[key]['reason'].removeprefix('Do not fit: ')
            elif state in ('mount','wire_land','reserved'):
                action={'mount':'mount','wire_land':'wire','reserved':'reserved'}[state]
                comment={'mount':'Match fixing hardware to the chassis study.','wire_land':'Resolve the harness, restraint and return separately.','reserved':'Leave D209 empty.'}[state]
            else:raise ValueError((key,state))
        output.append(dict(board=board,ref=ref,old_state=state,field_status=identity,board_value=pos['board_value'],
            footprint=pos['footprint'],board_part=pos['board_part'],schematic_part=pos['schematic_part'],
            old_selection=current,decision=action,trial=target,rating=limits,check=comment,source=link(record),approved=0))
    assert sorted(missing)==sorted(basis['unrecorded_native_part']) and len(missing)==51
    return output


def extras():
    output=[]
    for row in load('changes'):
        assert row['count']>0 and row['check'] and row['ratings']
        output.append(dict(**row,link=link(row['source']),approved=0))
    assert len(set(x['id'] for x in output))==len(output)
    assert sum(x['count'] for x in output if x['id']=='HREF')==24
    assert sum(x['count'] for x in output if x['part']=='CRCW1210820RFKEA')==4
    assert sum(x['count'] for x in output if x['id'] in ('Preamp midpoint','Output midpoint'))==16
    return output


def write():
    items=inventory()
    revision=extras()
    files=[M/'current-parts.csv',M/'three-board-purchase-position-counts.json',M/'purchase-ratings.json',
           REVIEW,BASE/'positions.json',BASE/'changes.json',BASE/'decisions.py',Path(__file__).resolve()]
    data=dict(hardware_verified=False,approved_quantity=0,description='Map original locations to trial options. Additional groups cover selected changes only. No assembly or ordering release.',
         inputs={os.path.relpath(f,R):digest(f) for f in files},total=len(items),by_action=dict(Counter(x['decision'] for x in items)),
         by_field=dict(Counter(x['field_status'] for x in items)),positions=items,additional_groups=revision)
    (OUT/'positions.json').write_text(json.dumps(data,indent=1,ensure_ascii=False)+'\n')
    with (OUT/'positions.csv').open('w',encoding='utf-8-sig',newline='') as file:
        fields=csv.DictWriter(file,fieldnames=list(items[0]),lineterminator='\n')
        fields.writeheader()
        fields.writerows(items)
    assert csv_rows(OUT/'positions.csv')==[dict(x,approved='0') for x in items]
    print(data['by_action'],data['by_field'])
    return data


if __name__=='__main__':write()
