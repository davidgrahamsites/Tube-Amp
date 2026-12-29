"""Compare the two widened divider nets to the verified ground drawing. Guard reused pad coordinates."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ground-return'))
from return_paths import *
import return_material as material
from film_source import publish


class Width(Drawing):
    def __init__(self,root):
        super().__init__(root,'ladder')
        self.changed=BASIC|{'HREF'}
        self.doc=self.e/'width.json'

    def signed(self):
        release.verify()
        a=read(self.doc)
        assert a['prior']==sha(release.BOARD) and a['pcb_hash']==sha(self.board)
        assert a['code']==sha(self.home/'spread_trace.py') and a['basis']==sha(self.home/'pitch.py')
        assert len(a['changes'])==17 and not any(a[k]for k in HOLD)
        assert all(r['new']>r['old']for r in a['changes'])
        assert {(r['net'],r['layer'])for r in a['changes']}=={('HREF','In5.Cu'),('B_PRE','In2.Cu')}

    def stamp(self):
        doc=super().stamp()
        for f in [Path(__file__),HERE/'evidence/paths.json']:
            doc['inputs'][str(f.relative_to(L))]=sha(f)
        return doc

    def compare(self):
        with patch.object(sys,'path',[str(p.MATCH.parent),*sys.path]):
            digest=runpy.run_path(str(p.MATCH))['digest']
        a,b=map(p.load_board,[release.BOARD,self.board])
        assert a.stackup==b.stackup and not b.stackup.defaults_used and not b.warnings
        assert a.edge.equals(b.edge) and len(b.edge.interiors)==17 and len(b.vias)==77
        ref=read(original.E/'paths.json')['copper']
        before,now=digest(a),digest(b)
        assert before==read(HERE/'evidence/paths.json')['copper']
        assert len(now)==117 and before.keys()==now.keys()==ref.keys()
        edits={k for k in now if now[k]!=ref[k]}
        assert edits==self.changed,(edits-self.changed,self.changed-edits)
        changed={k for k in now if now[k]!=before[k]}
        assert changed=={'B_PRE','HREF'},changed
        return b,now,sorted(edits)


def coordinates(d,check):
    import re
    d.signed()
    def placed(f):
        return re.findall(r'(?ms)^\t\(footprint\s.*?^\t\)$',f.read_text())
    base=placed(release.BOARD)
    assert len(base)==215 and base==placed(d.board),len(base)
    geo=read(HERE/'evidence/power-geometry.json')
    assert geo['pcb_hash']==sha(release.BOARD)
    geo.update(pcb_hash=sha(d.board),unchanged_rows_from=sha(release.BOARD),
        contours_from='Rebuild the trial in the external ladder directory with spread_trace.py.',
        audit_hash=sha(d.doc),comparison_hash=sha(Path(__file__)))
    publish(d.e/'power-geometry.json',geo,check)


if __name__=='__main__':
    assert __debug__
    d=Width(Path(sys.argv[1]))
    check='--check'in sys.argv
    coordinates(d,check)
    if 'material'in sys.argv:
        if not check:
            d.compare()
            material.build(d)
        print('width_paths.py',material.validate(d)['delta_mm2'])
    else:
        p.validate()
        if not check:
            with d.patched():p.build()
        v=d.validate(check)
        print('width_paths.py',len(v['changed']),len(v['branches']),len(v['ports']))
