"""Compare every physical pad to the exported netlist and lock the changed topology."""
from pathlib import Path
from xml.etree.ElementTree import parse
from collections import Counter
from hashlib import sha256
from tempfile import TemporaryDirectory
import subprocess,re,math,json,sys
import mount as m
from mount import p,f
import trials as t
sys.path.insert(0,str(p.L/'current'))
from adapter import load_board
HELD=t.HOLD
EXPECTED={
    ('R550','1'):'B_PRE',('R550','2'):f.MID[0],
    ('R551','1'):f.MID[0],('R551','2'):f.MID[1],
    ('R552','1'):f.MID[1],('R552','2'):'B_EARLY'
}


def sheet(file):
    root=parse(file)
    nodes=[((a.get('ref'),a.get('pin')),n.get('name')) for n in root.findall('.//nets/net')for a in n.findall('node')]
    pin=dict(nodes)
    assert len(pin)==len(nodes)
    refs=root.findall('.//components/comp')
    specs={c.get('ref'):[c.findtext('value'),c.findtext('footprint'),c.findtext("fields/field[@name='MPN']")]for c in refs}
    assert len(specs)==len(refs)
    return pin,specs


def identify(pin,specs,original,parts):
    assert len(original)==545 and len(parts)==236
    assert pin=={**original,**EXPECTED}
    assert set(specs)==set(parts)|set(f.REFS)
    for ref,old in parts.items():
        assert specs[ref]==(old if ref!='R17' else ['10k 5W','Renegade_B1:PAC5_P40','PAC500001002FAC000'])
    assert original['R17','1']==original['C13','1']==original['C25','1']=='B_PRE'
    assert original['R17','2']==original['C12','1']=='B_EARLY'
    for i,ref in enumerate(f.REFS):
        assert specs[ref]==['1M','Renegade_B1:'+m.LANDS[int(i==2)],m.RATING]
    assert set(pin.values())-set(original.values())==set(f.MID)
    return True


def damaged(pin,specs,old,parts):
    cases=[]
    for key in EXPECTED:
        a=dict(pin)
        del a[key]
        cases.append((a,specs))
        cases.append(({**pin,key:'GND'},specs))
    for r in f.REFS:
        for i,bad in enumerate(['100k','Renegade_B1:PAC5_P40','MFR1WSFTE52-1M']):
            a=list(specs[r])
            a[i]=bad
            cases.append((pin,{**specs,r:a}))
    cases.extend([({**pin,('R17','2'):'B_PRE'},specs),({**pin,('C12','1'):'B_PRE'},specs)])
    for a,b in cases:
        try:identify(a,b,old,parts)
        except AssertionError:continue
        raise AssertionError('Failed to detect changed schematic')
    return len(cases)

def placements(board):
    rp={x.ref:x for x in board.footprints}
    assert len(rp)==len(board.footprints)
    return rp


def pads(board):
    return Counter((p.ref,p.number,p.net,p.kind,p.shape,p.size,p.drill,tuple(p.layers))
        for p in board.pads() if p.number)


def compare(original,proposed,oldnet,newnet):
    old,parts=sheet(oldnet)
    pin,specs=sheet(newnet)
    identify(pin,specs,old,parts)
    failures=damaged(pin,specs,old,parts)
    a,b=map(load_board,(original,proposed))
    before,after=map(placements,(a,b))
    assert not b.warnings and len(before)==212 and len(after)==215 and set(after)-set(before)==set(f.REFS)
    pos=lambda dicts,ref:(dicts[ref].x,dicts[ref].y,dicts[ref].angle,dicts[ref].side,dicts[ref].value)
    moved={key for key in before if pos(before,key)!=pos(after,key)}
    assert moved=={'R17','H4'}
    assert len(b.edge.interiors)==len(a.edge.interiors)+2
    assert b.edge.exterior.equals(a.edge.exterior) and b.edge.area<a.edge.area
    diff=a.edge.area-b.edge.area
    nominal=sum((b-a)*1.3+math.pi*.65**2 for a,b in m.SLOTS)
    assert abs(diff-nominal)<.08,(diff,nominal)
    assert pads(a)==Counter({k:n for k,n in pads(b).items()if k[0]in before})
    raw=[p for p in b.pads()if p.number]
    assert all(pin[g.ref,g.number]==g.net for g in raw)
    assert len(raw)==546 and len(set((g.ref,g.number)for g in raw))==525
    changes={}
    for i,r in enumerate(f.REFS):
        footprint=after[r]
        assert footprint.value=='1M'and footprint.side=='top'
        for k,contact in enumerate(sorted(footprint.pads,key=lambda g:g.number)):
            assert len(contact.layers)==8 and contact.drill==1 and tuple(contact.size)==(1.8,1.8)
            assert contact.number==str(k+1) and contact.net==EXPECTED[r,str(k+1)]
            assert abs(contact.x-m.SITES[i][k])<1.e-6 and abs(contact.y-m.Y)<1.e-6
    for name in ['H4','R17',*f.REFS]:
        changes[name]=[dict(pin=g.number,net=g.net,x_mm=round(g.x,6),y_mm=round(g.y,6),
            hole_mm=g.drill,size_mm=g.size)for g in after[name].pads]
    identity=lambda d:sha256(json.dumps(sorted(d.items())).encode()).hexdigest()
    assert len(b.tracks)-len(a.tracks)==sum(len(q[-1])-1 for q in m.RUNS)-sum(len(x)==5 for x in r_removed())
    assert len(b.vias)==len(a.vias)-1
    return dict(source=p.sha(original),candidate=p.sha(proposed),before=identity(old),after=identity(pin),
        original_pins=len(old),revised_pins=len(pin),all_pad_sites=len(raw),unique_board_pins=525,
        schematic_parts=len(specs),footprints=len(after),tracks=len(b.tracks),vias=len(b.vias),zones=len(b.zones),
        faults_detected=failures,changes=changes,additional_slots=len(m.SLOTS),slot_area_mm2=diff,
        nominal_slot_mm2=nominal,new_parts={r:specs[r] for r in f.REFS},**HELD)


def r_removed():
    return m.r.REMOVE


def run(cli,root):
    with TemporaryDirectory(prefix='power-pin-') as folder:
        files=[]
        for i,path in enumerate([p.PARENT,root]):
            dest=Path(folder)/f'board{i}.xml'
            subprocess.run([cli,'sch','export','netlist','--format','kicadxml','-o',dest,
                (path/p.BOARD).with_suffix('.kicad_sch')],capture_output=True,check=True)
            files.append(dest)
        return compare(p.PARENT/p.BOARD,root/p.BOARD,*files)


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1])
    p.verify()
    if '--cache' in sys.argv:
        proof=compare(p.PARENT/p.BOARD,root/p.BOARD,root/'parent.xml',root/'trial.xml')
    else:proof=run(sys.argv[2],root)
    proof['method']=p.sha(Path(__file__))
    print('identity.py',proof['candidate'],proof['faults_detected'],'faults isolated',flush=True)
    if '--trial'not in sys.argv:t.issue('identity',proof,'--check'in sys.argv)
