"""Reuse the original source ports and regenerate only changed electrical groups."""
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
sys.path.insert(0,str(L/'direct-return'))
import direct_paths as parent
from direct_paths import original,read,sha,HOLD,runpy,patch,p
PRIOR=L/'direct-review'/original.PCB
BEFORE=parent.E/'paths.json'


class Audio(parent.Direct):
    def __init__(self,root):
        super().__init__(root)
        self.home=HERE
        self.name='audio'
        self.e=E
        self.folder=root/'board/audio'
        self.board=self.folder/original.PCB.name
        self.doc=E/'trace.json'
        self.table=E/'paths.npz'
        self.out=E/'paths.json'
        self.changed={'+15V'}

    def signed(self):
        doc=read(self.doc)
        key=read(BEFORE)
        assert all(sha(L/k)==v for record in (doc,key)for k,v in record['inputs'].items())
        assert sha(self.board)==doc['pcb_hash'] and sha(PRIOR)==doc['prior']==key['pcb_hash']
        assert not any(record[k]for record in (doc,key) for k in HOLD)
        assert doc['width_mm']==1.6

    def stamp(self):
        self.signed()
        files=[Path(__file__),self.doc,BEFORE,Path(parent.__file__),Path(parent.common.__file__),
               Path(p.__file__),p.MATCH,p.old.BRANCH,p.old.OUT]
        return dict(inputs={str(f.relative_to(L)):sha(f) for f in files},prior=sha(PRIOR),
                   pcb_hash=sha(self.board),revision=p.version(),**HOLD)

    def compare(self):
        with patch.object(sys,'path',[str(p.MATCH.parent),*sys.path]):
            digest=runpy.run_path(str(p.MATCH))['digest']
        a,b=map(p.load_board,[PRIOR,self.board])
        assert not b.stackup.defaults_used and not b.warnings and a.stackup==b.stackup
        assert a.edge.equals(b.edge) and len(b.edge.interiors)==17
        assert len(b.vias)==len(a.vias)==76 and len(b.tracks)==len(a.tracks)==1069
        old=read(BEFORE)['copper']
        now=digest(b)
        assert old==digest(a) and len(now)==117 and old.keys()==now.keys()
        change={k for k,v in now.items()if old[k]!=v}
        assert self.changed==change,change
        doc=read(self.doc)
        for ref,k,width in [(a,'old_mm',.8),(b,'new_mm',doc['width_mm'])]:
            t=[z for z in ref.tracks if z.net=='+15V' and z.layer=='In2.Cu']
            path=[tuple(c)for c in doc[k]]
            assert len(t)==3 and all(z.width==width for z in t)
            assert {(z.start,z.end)for z in t}==set(zip(path,path[1:]))
        return b,now,sorted(change)


if __name__=='__main__':
    assert __debug__
    d=Audio(Path(sys.argv[1]))
    p.validate()
    if '--check'not in sys.argv:
        with d.patched():p.build()
    v=d.validate(True)
    print('audio_paths.py',v['changed'],v['foil']['+15V']['mohm'])
