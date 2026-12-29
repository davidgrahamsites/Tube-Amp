"""Compare two independent KiCad variants to the signed film drawing. Reuse the same current probes."""
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
import sys,runpy
HERE=Path(__file__).resolve().parent
L=HERE.parent
sys.path.insert(0,str(L/'film-heat'))
import film_paths as p
import film_source as original
from film_source import read,sha,HOLD
import return_issue as release
BASIC={'GND','B_SCREEN','B_PRE','B_RAW','B_EARLY','SCREEN_LIMITED','SCREEN_MON'}
MORE={'HREF',*[f'HTR_{w}_{i}'for w in ('UP','LOW')for i in range(1,7)]}


class Drawing:
    def __init__(self,root,name):
        assert name in ('return','ladder')
        self.name=name
        self.home=HERE if name=='return'else L/'ladder-spacing'
        self.folder=root/'board'/name
        self.board=release.BOARD if name=='return'else self.folder/'PowerControl_B.kicad_pcb'
        self.e=self.home/'evidence'
        self.out=self.e/'paths.json'
        self.table=self.e/'paths.npz'
        self.doc=release.DOC if name=='return'else self.e/'pitch.json'
        self.changed=BASIC if name=='return'else BASIC|MORE

    def signed(self):
        r=release.verify()
        if self.name=='return':
            assert sha(self.board)==r['readback']['board_hash']
        else:
            a=read(self.doc)
            assert a['prior']==sha(release.BOARD)
            assert a['pcb_hash']==sha(self.board) and a['code']==sha(self.home/'pitch.py')
            assert len(a['moves'])==24 and not any(a[k]for k in HOLD)

    def stamp(self):
        self.signed()
        files=[Path(__file__),release.DOC,self.doc,original.E/'paths.json',original.E/'paths.npz',Path(p.__file__),Path(release.__file__),p.MATCH]
        return dict(inputs={str(f.relative_to(L)):sha(f)for f in files},prior=sha(original.TARGET),
            pcb_hash=sha(self.board),revision=p.version(),**HOLD)

    def compare(self):
        with patch.object(sys,'path',[str(p.MATCH.parent),*sys.path]):
            digest=runpy.run_path(str(p.MATCH))['digest']
        a,b=map(p.load_board,[original.TARGET,self.board])
        assert a.stackup==b.stackup and not b.stackup.defaults_used and not b.warnings
        assert len(b.edge.interiors)==17 and a.edge.exterior.equals(b.edge.exterior)
        assert (self.name=='return')==a.edge.equals(b.edge)
        old=read(original.E/'paths.json')
        before,now=digest(a),digest(b)
        assert len(b.vias)==77 and len(now)==117 and before==old['copper']and now.keys()==before.keys()
        edits={k for k in now if now[k]!=before[k]}
        assert edits==self.changed,(edits-self.changed,self.changed-edits)
        return b,now,sorted(edits)

    @contextmanager
    def patched(self):
        base=p.references
        reference=read(original.E/'paths.json')
        def previous():
            f,g,b=base()
            f.update(reference['foil'])
            g.update(reference['ports'])
            b.update(reference['branches'])
            return f,g,b
        with patch.multiple(p,OUT=self.out,TABLE=self.table,compare=self.compare,stamp=self.stamp,references=previous):
            yield

    def validate(self,deep=False):
        with self.patched():
            doc=p.validate(deep)
            assert all(v['within_copper_budget']for v in doc['branches'].values())
            return doc


if __name__=='__main__':
    assert __debug__
    d=Drawing(Path(sys.argv[1]),sys.argv[2])
    p.validate()
    if '--check'not in sys.argv:
        with d.patched():p.build()
    v=d.validate('--check'in sys.argv)
    print('return_paths.py',d.name,len(v['changed']),len(v['branches']),len(v['ports']))
