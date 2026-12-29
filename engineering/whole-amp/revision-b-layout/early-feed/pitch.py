"""Extend only the Power R17 site in a private test project derived from the discharge review."""
from pathlib import Path
import json,hashlib,shutil,sys
HERE=Path(__file__).resolve().parent
L=HERE.parent
PARENT=L/'discharge-review'
RECORD=L/'can-performance/evidence/project.json'
SRC=Path('library/Renegade_B1.pretty/PAC5_P32.kicad_mod')
NEW=SRC.with_name('PAC5_P40.kicad_mod')
SYM=Path('library/B1_power.kicad_sym')
BOARD=Path('power/PowerControl_B.kicad_pcb')
SHEET=Path('power/03_rails.kicad_sch')
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
DESCRIPTION='Vishay PAC500001002FAC000. Straight lead review. Check the maximum body, coating and bend radii. Do not release.'
TEXT='PAC500001002FAC000 review envelope. Check formed leads. Verify against the actual part before release.'


def one(s,src,dst):
    assert s.count(src)==1,src
    return s.replace(src,dst)


def area(s,start,end):
    i=s.index(start)
    j=s.index(end,i+len(start))
    return s[:i],s[i:j],s[j:]


def line(s,uid,old,new):
    assert s.count(uid)==1
    i=s.index(uid)
    start=s.rindex('(segment',0,i)
    before,route,after=s[:start],s[start:i],s[i:]
    assert '(width 0.5)'in route and '(layer "F.Cu")'in route
    for header,p,q in zip(('start','end'),old,new):
        route=one(route,'('+header+' '+p+')','('+header+' '+q+')')
    return before+route+after


def board(s):
    pre,target,post=area(s,'(footprint "Renegade_B1:PAC5_P32"','\n\t(footprint ')
    assert '"Reference" "R17"'in target and '"MPN" "PAC500001002FAC000"'in target
    for old,new in [('PAC5_P32','PAC5_P40'),(TEXT,DESCRIPTION),('(at 6.9 50 90)','(at 6.9 54 90)'),
         ('(at 35.454 0 0)','(at -4 0 0)'),('(at 16 6.1 90)','(at 20 6.1 90)'),
         ('(end 34.45 5.75)','(end 42.45 5.75)'),('(start 3.5 -4.5)','(start 7 -3.75)'),
         ('(end 28.5 4.5)','(end 33 3.75)'),('(at 32 0 90)','(at 40 0 90)')]:
        target=one(target,old,new)
    updated=pre+target+post
    for key,a,b in [
        ('1c5d4ca9-4132-5ac6-a168-f2b92dd3a36a',('6.875 50','9.25 50'),('6.9 54','6.9 52.35')),
        ('c3ab33a4-a50f-5cc4-b82d-54bb5d5d651a',('9.25 50','50 9.25'),('6.9 52.35','50 9.25')),
        ('acd0b73f-e381-5b44-82a9-fc6d2ac532df',('6.875 18','13 18'),('6.9 14','17 14')),
        ('9f6dccda-0077-5d31-bb46-dc9dce651ede',('13 18','21.75 9.25'),('17 14','21.75 9.25'))]:
        updated=line(updated,key,a,b)
    return updated


def land(s):
    assert s.count('PAC5_P32')==2 and s.count('16.0')==2
    s=s.replace('PAC5_P32','PAC5_P40').replace('16.0','20.0')
    for a,b in [(TEXT,DESCRIPTION),('34.45 5.75','42.45 5.75'),('3.5 -4.5','7.0 -3.75'),
                         ('28.5 4.5','33.0 3.75'),('(at 32 0)','(at 40 0)')]:
        s=one(s,a,b)
    return s


def verify():
    origin=read(RECORD)
    assert not any(origin[k]for k in ('release','operation_authorized','hardware_verified'))
    assert len(origin['candidate'])==67 and sha(PARENT/BOARD)==origin['board_hash']
    assert all(sha(PARENT/k)==h for k,h in origin['candidate'].items())
    return origin['candidate']


def stage(root):
    assert root.is_absolute() and L.parents[2] not in (root,*root.parents) and root.name=='early-feed'
    assert not root.exists() or not list(root.iterdir())
    origin=verify()
    root.mkdir(exist_ok=True,parents=True)
    assert root.parts[-4:]==('engineering','whole-amp','revision-b-layout','early-feed')
    # Use the signed project tables unchanged. Resolve the read-only external libraries in this private workspace.
    for rel in ['whole-amp/revision-b/cad/library','whole-amp/libraries','whole-amp/three-board-layout/packages',
                'component-selection/footprints']:
        p=root.parents[2]/rel
        target=(L.parents[1]/rel).resolve()
        assert target.is_dir()
        p.parent.mkdir(exist_ok=True,parents=True)
        if not p.is_symlink():
            assert not p.exists()
            p.symlink_to(target,target_is_directory=True)
        assert p.resolve()==target
    for name in origin:
        part=Path(name)
        path=root/(NEW if part==SRC else part)
        path.parent.mkdir(exist_ok=True,parents=True)
        s=PARENT/part
        if part==SRC:path.write_text(land(s.read_text()))
        elif part in (SYM,SHEET):
            text=s.read_text()
            assert text.count('PAC5_P32')==(2 if part==SHEET else 1)
            path.write_text(text.replace('PAC5_P32','PAC5_P40'))
        elif part==BOARD:path.write_text(board(s.read_text()))
        else:shutil.copyfile(s,path)
    (root/'origin.json').write_text(json.dumps(dict(receipt=sha(RECORD),factory=sha(Path(__file__)),
        previous=sha(PARENT/BOARD),initial=sha(root/BOARD),release=False),indent=1)+'\n')
    assert verify()==origin
    print('pitch.py',len(origin),'checked sources. Staged Power R17 at 40 mm.')


if __name__=='__main__':
    assert __debug__
    stage(Path(sys.argv[1]).resolve())
