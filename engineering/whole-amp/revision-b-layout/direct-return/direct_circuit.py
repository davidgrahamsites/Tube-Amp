"""Compare the direct route with the film reference. Load each changed branch and shifted land once."""
from direct_paths import *
import direct_material as layers
import return_circuit as earlier
from return_circuit import basis,ref,runner,stack,main,plug,parent
from return_plane import check as verify_plane
FILE=E/'ground.json'


class Layout(earlier.Layout):
    def __init__(self,root,key='direct'):
        assert key=='direct'
        self.d=d=Direct(root)
        self.STORE=d.name
        self.POWER=d.board
        self.geometry=E/'power-geometry.json'

    def stamp(self):
        d=self.d
        files=[Path(__file__),self.geometry,d.doc,d.out,d.table,d.e/'stack.json',FILE,E/'power-audit.json',
               Path(layers.__file__),Path(earlier.__file__),Path(common.__file__),
               HERE/'direct_paths.py',HERE/'direct_plane.py',L/'ground-return/return_plane.py']
        return dict(parent.stamp(),**{str(f.relative_to(L)):sha(f)for f in files})

    def grids(self,folder,h):
        d=self.d
        assert d.folder==folder/d.name
        record=layers.validate(d)
        with layers.mapped(d):pg=stack.mesh.load(d.folder,'power',h)
        step=folder/parent.parent.STORE
        with main.mode():
            main.grid.check(step)
            with main.grid.mapped():mg=stack.mesh.load(step,'main',h)
        plug.grid.verify(folder/'plug')
        with plug.grid.mapped():rg=stack.mesh.load(folder/'plug','reverb',h)
        return record,pg,mg,rg

    def positions(self):
        previous=parent.positions()['parts']
        geo=read(self.geometry)
        parts={k:v for k,v in geo['parts'].items()if k not in ref.EXTRA}
        moved=read(self.d.doc)['moves']
        assert {k for k,v in previous.items()if v!=parts[k]}==set(moved)
        for k,(old,new)in moved.items():
            for a,b in zip(previous[k]['pads'],parts[k]['pads'],strict=True):
                assert a[3]==old and b[3]==new and a[:3]+a[4:]==b[:3]+b[4:]
        return dict(geo,parts=parts)

    def merge(self,folder):
        previous,expected=parent.merge(folder)
        d=self.d
        paths=d.validate()
        record=read(FILE)
        assert all(sha(L/k)==v for k,v in record['inputs'].items())
        assert record['pcb_hash']==sha(d.board)==paths['pcb_hash']
        assert paths['revision']==record['revision'] and paths['prior']==record['prior']==sha(parent.POWER)
        verify_plane(record['group'])
        ground=dict(record,net_hash=paths['copper']['GND'])
        assert set(paths['changed']).isdisjoint({'CTRL_RAW',*ref.SERIES})
        with patch.dict(basis.BOARDS,power=d.board):
            basis.update(folder,'power',paths,ground,paths['foil'],paths['ports'],d.table)
        enable=folder/'power-enable.json'
        spec=read(enable)
        assert spec['geometry_hash']==sha(parent.POWER)
        assert paths['copper']['CTRL_RAW']==previous['copper']['CTRL_RAW']
        basis.save(enable,dict(spec,geometry_hash=sha(d.board)))
        expected['power'].update(paths['foil'])
        expected['power']['GND']=ground['group']
        return previous,expected


if __name__=='__main__':
    from return_cases import run
    import gc
    assert __debug__
    base=Path(sys.argv[1])
    trial=Layout(base)
    for key in sys.argv[2:]:
        if key.startswith('--'):continue
        run(base/'board',trial,key,'--check'in sys.argv,'--pilot'in sys.argv)
        gc.collect()
