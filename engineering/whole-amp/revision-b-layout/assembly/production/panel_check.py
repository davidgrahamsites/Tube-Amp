"""Verify the previous and revised J902 from independent temporary plots."""
import j902,films,shutil,hashlib
from plot import work,REVIEW
from transfer import coordinates,drills
from loopviz.io.base import load_board
def check(path,d,tmp):
    parent=tmp/'before_panel'
    parent.mkdir()
    p=parent/path.name
    original=j902.native(path.read_text(),True)
    p.write_text(original)
    prior=hashlib.sha256(p.read_bytes()).hexdigest()
    assert prior=='e57ddbb0293e73f7f96f3b4f362166a24b242381558d5d2591e736aeb2129f6c'
    assert j902.native(original)==path.read_text()
    assert (REVIEW/'Renegade_P1.pretty'/j902.STOCK.name).read_text()==j902.footprint()
    for suf in ('.kicad_pro','.kicad_dru'):shutil.copyfile(path.with_suffix(suf),p.with_suffix(suf))
    old=parent/p.stem
    work(p,old)
    def report(folder,cad):
        b=load_board(cad)
        result=films.openings(folder,'B',list(b.pads()),b.vias)
        h=drills(folder,b,6)
        pins=[q for q in b.pads()if q.ref=='J902']
        assert len(pins)==3 and all(q.drill==.75 for q in pins)
        return dict(contacts=[[q.number,q.x,q.y,q.net]for q in pins],dim=pins[0].size,
            ring=round((min(pins[0].size)-.75)/2,5),drills=h,placement=coordinates(folder,b),
            minimum_ink=result['print']['minimum_within_08'],mask=result['mask']['within_2'],thin=result['print']['thin'])
    a,b=report(old,p),report(d,path)
    assert all(a[k]==b[k]for k in ('placement','drills','contacts'))
    assert a['ring']==.225 and b['ring']==.32 and b['minimum_ink'][0]>.15 and b['thin']==0
    return dict(previous=prior,before=a,after=b,scope='P1 review only. The panel CAD changed at J902. Check the finished plated hole tolerance and the actual housing before release.')
