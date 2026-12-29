"""Reconcile the B1 parts register once. Keep unselected circuits visible."""
import ast
import csv
from collections import Counter
from sources import B, REV, digest

USES=B/'build-review/evidence/uses.csv'
KIT=REV/'kit/scope.py'
BOARD={'PowerControl':'Power','Main':'Main','Reverb':'reverb'}
PANEL={'J1':'in','J2':'foot','J3':'send','J4':'return','J5':'jack','S3':'S3',
       'SW1 SW2':'SW1 SW2','REVERB EXP':'exp','Knobs':'controls'}
AUX={'C151':'c151','R151':'r151','R234':'r234','R605':'r605','R36':'V5','R37':'V6',
     'V5 V6':'V5 V6','Output midpoint':'V5 V6','Doubler capacitors':'hd1 hd2',
     'Converter':'conv','Two reservoirs':'c1 c2','Inlet':'IEC','Fuse bodies':'line',
     'Fuse caps':'line','Supply':'LRS','T1':'T1','OT':'OT','AUX':'AUX'}
VALVES={'V1':'V12','V2':'V12','V3':'V34','V4':'V34','V5':'V5','V6':'V6'}
# Count each original list use once. A link to multiple groups is one shared request.
def classify(row,plan,data):
    group,ref,mpn,count,scope=(row[k] for k in ('group','ref','mpn','pcs','scope'))
    if group in ('Contact','Mate'):
        key=BOARD[{'main':'Main','reverb':'Reverb','power':'PowerControl'}[scope]]
        assert ref in plan['boards'][key]['ports'],row
        return key,'Plug allowance'
    if scope in ('part','interface'):
        key=BOARD[group]
        assert ref in data['parts'][key.lower()]['parts'],row
        if scope=='interface':
            assert ref in plan['boards'][key]['ports']
        return key,'Board position'
    if scope=='external':
        assert ref=='R605' and count=='1' and mpn=='CPF3220R00FKEE6'
        return 'r605','Leave board space empty'
    assert scope=='Separate study'
    if group=='Sockets':
        if ref in VALVES:
            return VALVES[ref],'Socket space'
        target,=[name for name in BOARD.values() if ref in data['parts'][name.lower()]['parts']]
        return target,'Socket on board'
    if group=='Controls':
        if ref.startswith('RV'):
            assert data['panels']['part_info'][ref]['part']==mpn
        return 'controls','Control group'
    if group=='Protection':
        assert mpn=='LRS-50-24'
        return 'LRS','Use LRS-75-24 trial instead'
    if group=='Tubes':
        assert mpn=='EL34R-47MM'
        return 'V5 V6','Retainers only'
    return (PANEL|AUX)[ref],'Off board'


def inventory(plan,data):
    with USES.open(encoding='utf-8',newline='') as f:
        uses=list(csv.DictReader(f))
    out=[]
    for row in uses:
        groups,status=classify(row,plan,data)
        assert set(groups.split())<=plan['pieces'].keys()
        out.append(dict(**row,groups=groups.split(),treatment=status))
    board={key:{x['ref'] for x in out if x['groups']==[key] and x['treatment']=='Board position'}
           for key in BOARD.values()}
    for key,refs in board.items():
        native=set(data['parts'][key.lower()]['parts'])
        extra={k for k in native if k.startswith('H')}
        if key=='reverb':
            extra.update(['R605','NT630'])
        assert refs.isdisjoint(extra) and native==refs|extra
    assert len(out)==573 and sum(map(len,board.values()))==433
    categories=Counter(x['treatment'] for x in out)
    assert categories['Plug allowance']==86
    return dict(uses=len(out),sha256=digest(USES),counts=dict(categories),rows=out,
                unpriced_native_exceptions=['14 mounting holes','NT630 copper tie','R605 vacant'],
                population_verified=False)

# These groups have no released complete board or assembly. Record the owner
# of the space and the missing evidence even when several circuits share a bay.
FUNCTIONS={
    'Tube complement':'V12 V34','Output pair':'V5 V6','Speaker':'driver',
    'Speaker hardware':'driver jack','HT choke':'L1','AC cord':'IEC',
    'Earth hardware':'PE','Voltage selector':'selector','Fuses':'line',
    'Branch protection':'branch fu1 fu2 ac A B','Control power':'break',
    'Primary cutoff':'K1 K2 A B','Restart sensing':'proof PWR',
    'Charge':'PWR proof p1 p2 p3 p4 kt1 kt2 kt3 rh1 rh2 rh3 rh4 rh5','Bias':'Power proof',
    'Cathode protection':'V5 V6 PWR','Screen and preamp':'S51 S52 S53 S54 PWR',
    'Floating heater':'hd1 hd2 conv heat','Output heat':'heat ballast','Pilot':'controls',
    'Thermal parts':'fins r151 r234 Power','Controller':'Power proof',
    'Logic trip':'Power proof','Tap damping':'r151 c151','Reset':'SW3',
    'Expression':'expr exp','Expression electronics':'expbrd',
    'Return power':'T05 reverb','Return transformer':'FX','Socket hardware':'Main Power reverb',
    'Harness':'trunks','Panel and chassis':'frame','Mounts':'Main Power reverb',
    'Board set':'Main Power reverb','Consumables and fixtures':'bench'
}
LIMITS={
    'Speaker':'Check the 8-inch alternative separately. The 10-inch choice stays open.',
    'Speaker hardware':'Model the ring and fasteners. Check the seal, leads and plugs separately.',
    'AC cord':'External only. Keep the inlet accessible.',
    'Earth hardware':'Reserve a fixed stud. Verify the full bond tree.',
    'Branch protection':'Keep the auxiliary fuse and both pilot fuses. Check the secondary fuses.',
    'Primary cutoff':'Check drives, feedback and suppression separately.',
    'Bias':'Check the isolated bias source and both sense paths.',
    'Pilot':'Use the top opening. Keep the AC pilots separate.',
    'Return power':'Keep K separate from B1. No bridge integration credit.',
    'Thermal parts':'Check U210 and both external thermal paths separately.',
    'Charge':'Check the three reed positions and five resistor bodies. Verify the extra controls and thermal mounts.',
    'Harness':'Power paths cover only a fraction of the required wiring.',
    'Panel and chassis':'Check brackets, covers and each carrier.',
    'Mounts':'Use 14 B1 axes and four additional K axes.',
    'Consumables and fixtures':'Outside the installed cabinet.'
}


def open_items(plan,rows):
    node,=[n for n in ast.parse(KIT.read_text()).body if isinstance(n,ast.Assign)
           and n.targets[0].id=='OPEN']
    out=[]
    special={'bench','trunks','driver','frame'}
    seen={ref for v in rows for ref in v['groups']}
    for key,count,title,path,_ in ast.literal_eval(node.value):
        zone=FUNCTIONS[key].split()
        assert set(zone)<=plan['pieces'].keys()|special
        seen.update(zone)
        out.append(dict(name=key,quantity=count,groups=zone,source=path,
                        note=LIMITS.get(key,'Verify the complete assembly in this space.')))
    assert set(FUNCTIONS)=={x['name']for x in out} and len(out)==35
    # Stock and new T06 studies supplement the B1 list.
    extra={'tank':'Received M8EB2C1B','LRS':'LRS-75-24 replaces the earlier fit study',
           'ac':'Four surge resistors','A':'AC pilot A','B':'AC pilot B',
           'branch':'Auxiliary feed','T05':'K geometry only'}
    assert set(plan['pieces'])<=seen|extra.keys(),set(plan['pieces'])-seen-extra.keys()
    return dict(sha256=digest(KIT),count=len(out),items=out,supplement=extra,release=False)
