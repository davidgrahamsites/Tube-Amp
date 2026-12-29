"""Calculate the altered current groups for the shorter route and two displaced strings."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
sys.path.insert(0,str(L/'ground-return'))
import return_paths as common
from return_paths import Drawing,sha,read,HOLD,p,patch,runpy,original
ROUTE=E/'route.json'


class Direct(Drawing):
    def __init__(self,root):
        super().__init__(root,'return')
        self.home=HERE
        self.e=E
        self.name='direct'
        self.folder=root/'board/direct'
        self.board=self.folder/original.PCB.name
        self.doc=ROUTE
        self.table=E/'paths.npz'
        self.out=E/'paths.json'
        self.changed={'GND','HREF','B_RAW','B_PRE',*['BLEED_'+a+str(n) for a in 'AB' for n in (1,2,3)]}

    def signed(self):
        original.inspect()
        doc=read(self.doc)
        assert sha(self.board)==doc['pcb_hash'] and doc['prior']==sha(original.TARGET)
        assert all(sha(L/k)==v for k,v in doc['inputs'].items())
        assert not any(doc[k]for k in HOLD)
        assert len(doc['moves'])==8 and len(doc['divider'])==17

    def stamp(self):
        self.signed()
        files=[Path(__file__),self.doc,Path(common.__file__),HERE/'direct_plane.py',
               original.E/'paths.json',original.E/'paths.npz',Path(p.__file__),p.MATCH]
        return dict(inputs={str(f.relative_to(L)):sha(f) for f in files},prior=sha(original.TARGET),
                    pcb_hash=sha(self.board),revision=p.version(),**HOLD)

    def compare(self):
        with patch.object(sys,'path',[str(p.MATCH.parent),*sys.path]):
            digest=runpy.run_path(str(p.MATCH))['digest']
        a,b=map(p.load_board,[original.TARGET,self.board])
        assert not b.stackup.defaults_used and not b.warnings and a.stackup==b.stackup
        assert a.edge.exterior.equals(b.edge.exterior) and len(b.edge.interiors)==len(a.edge.interiors)==17
        assert len(b.vias)==len(a.vias)==76 and len(b.tracks)==1069
        old=read(original.E/'paths.json')['copper']
        now=digest(b)
        assert old==digest(a) and len(now)==117 and old.keys()==now.keys()
        edits={k for k,v in now.items()if old[k]!=v}
        assert self.changed==edits,(edits-self.changed,self.changed-edits)
        return b,now,sorted(edits)


if __name__=='__main__':
    assert __debug__
    d=Direct(Path(sys.argv[1]))
    p.validate()
    if '--check'not in sys.argv:
        with d.patched():p.build()
    v=d.validate('--check'in sys.argv)
    print('direct_paths.py',len(v['changed']),len(v['branches']),len(v['ports']))
