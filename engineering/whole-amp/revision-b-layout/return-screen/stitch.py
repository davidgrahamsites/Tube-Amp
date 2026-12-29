"""Run disposable ground-via comparisons. Save results only. Never write to fitted B1."""
import json,os,sys,shutil,subprocess,tempfile
from collections import Counter
from pathlib import Path
from uuid import NAMESPACE_URL,uuid5
from shapely import union_all,Point
from sheet import E,L,load_board,planes,digest,read
from landmarks import changing,sheets
from sites import candidates
sys.path.insert(0,str(L/'build-review'))
import native_jobs as jobs

CHANGES={'main':[(0,'FX_TRIM')],'power':[(1,'RESET_RAW_N'),(30,'CH_ALLOW')]}


def place(text,point):
    x,y=point
    lines=['(via',f'\t(at {x} {y})','\t(size 0.95)','\t(drill 0.4)',
           '\t(layers "F.Cu" "B.Cu")','\t(net "GND")',
           f'\t(uuid "{uuid5(NAMESPACE_URL,"Renegade FB-516 "+str(point))}")',')']
    pos=text.index('\n\t(via\n')
    return text[:pos]+'\n\t'+'\n\t'.join(lines)+text[pos:]


def refill(path,expected_creepage=False):
    assert jobs.BASE.resolve() not in path.resolve().parents
    assert any(p.name.startswith('fb516-')for p in path.resolve().parents)
    report=path.with_suffix('.json')
    code=subprocess.run([jobs.CLI,'pcb','drc','--severity-all','--all-track-errors','--refill-zones',
                         '--save-board','--schematic-parity','--format','json','-o',str(report),str(path)],
                        text=True,capture_output=True)
    assert code.returncode==0,(code.stderr[-330:],code.stdout[-330:])
    u=json.loads(report.read_bytes())
    assert not u['unconnected_items'] and not u['schematic_parity']
    types=Counter((s['severity']+' '+s['type'])for s in u['violations'])
    if expected_creepage:
        assert types and set(types)=={'error creepage'}
        details=[v['description']for v in u['violations']]
        assert any("7.4231" in v for v in details) and any("2.5638" in v for v in details)
        return dict(counts=types,ignored=u.get('ignored_checks',[]),parity=0,unconnected=0,
                    accepted=False,details=details)
    assert not any(m.startswith('error')for m in types),u['violations'][:2]
    return dict(counts=types,ignored=u.get('ignored_checks',[]),parity=0,unconnected=0)


def paths(root):
    tmp=root/'engineering/whole-amp/revision-b-layout/mated-review'
    shutil.copytree(jobs.BASE,tmp)
    for name in ['../../revision-b/cad/library','../../../component-selection/footprints',
                 '../../libraries','../../three-board-layout/packages']:
        out=(tmp/name).resolve()
        out.parent.mkdir(exist_ok=True,parents=True)
        out.symlink_to((jobs.BASE/name).resolve(),target_is_directory=True)
    return tmp


def uniform(b):
    def same(x):
        return sorted(x,key=str)
    return (same((p.ref,p.number,p.net,p.x,p.y)for p in b.pads()),
            same((t.net,t.layer,t.start,t.end,t.width)for t in b.tracks),
            same((v.net,v.x,v.y,v.drill)for v in b.vias if v.net!='GND'))


def areas(board):
    return {(z.net,l):g for z in board.zones if z.net!='GND'for l,g in z.fills.items()}


def trial(directory,k):
    b,h=read(k)
    f=directory/k/(jobs.BOARDS[k]+'.kicad_pcb')
    assert digest(f)==h
    source=f.read_text()
    baseline=refill(f)
    a=load_board(f)
    assert not a.warnings and uniform(b)==uniform(a)
    pins=planes(a)
    before=list(changing(a,pins))
    options={i:(v,z)for i,v,z in candidates(a,k,pins,before)}
    checks=[]
    for i,n in CHANGES[k]:
        v,option=options[i]
        assert option and v['net']==n and option[0]<v['distance']
        xy=option[1]
        f.write_text(place(source,xy))
        run=refill(f)
        assert run==baseline,(k,n,run,baseline)
        c=load_board(f)
        assert not c.warnings and len(c.vias)==len(a.vias)+1
        assert uniform(a)==uniform(c)
        new=planes(c)
        shifts=list(changing(c,new))
        after,=[d for d in shifts if d['net']==n and d['center']==v['center']]
        assert abs(after['distance']-option[0])<1e-6 and after['barrel']==list(xy)
        assert len(before)==len(shifts)
        current=sheets(c,new)
        diff={}
        for key,metal in areas(a).items():
            patch=areas(c)[key]
            if patch.symmetric_difference(metal).area>.00001:
                diff['/'.join(key)]=dict(removed=metal.difference(patch).area,
                                         added=patch.difference(metal).area)
        assert all(x['continuous']for x in current['layers'].values())
        checks.append(dict(via=xy,before=v,after=after,other_fills=diff,
                           plated=current['plated'],drc=run,issued=False))
        print(k,n,v['distance'],after['distance'],diff,flush=True)
    assert read(k)[1]==h
    return dict(source=h,baseline=baseline,cases=checks)


def study():
    jobs.receipt()
    version=subprocess.check_output([jobs.CLI,'version'],text=True).strip()
    assert version=='10.0.6',version
    with tempfile.TemporaryDirectory(prefix='fb516-')as d:
        boxes=paths(Path(d))
        result={k:trial(boxes,k)for k in CHANGES}
    jobs.receipt()
    return dict(boards=result,kicad=version,hardware=False,issue=False)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Keep checks enabled')
    d=study()
    path=E/'studies.json'
    txt=json.dumps(d,sort_keys=True,indent=1,allow_nan=False)+'\n'
    if sys.argv[1:]==['--save']:path.write_text(txt)
    assert path.read_text()==txt
