"""Use the same 266 groups on the return trial and the inner copper trial. Hold both upper boards fixed."""
from return_paths import HERE,L,Drawing,Path,sys,sha,read,patch,p,contextmanager,release
import return_paths as checks
import return_material as layers
import return_plane as plane
import film_circuit as parent
from film_circuit import basis,ref,runner,stack,main,plug


class Layout:
    def __init__(self,root,key):
        if key=='return':
            d=Drawing(root,key)
        else:
            assert key=='ladder'
            sys.path.insert(0,str(L/'ladder-spacing'))
            from width_paths import Width
            d=Width(root)
        self.d=d
        self.STORE=d.name
        self.POWER=d.board
        self.geometry=d.e/'power-geometry.json'

    def identities(self):
        self.d.signed()
        return dict(parent.identities(),power=sha(self.POWER))

    def stamp(self):
        d=self.d
        files=[Path(__file__),self.geometry,d.doc,d.out,d.table,d.e/'stack.json',plane.FILE,
              Path(layers.__file__),Path(plane.__file__),Path(checks.__file__),HERE/'evidence/paths.json',
              Path(release.__file__),release.DOC]
        if d.name=='ladder':
            files += [d.home/'width_paths.py',d.home/'spread_trace.py',d.home/'pitch.py']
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
        base=parent.positions()
        geo=read(self.geometry)
        assert geo['parts']==read(parent.GEOMETRY)['parts']
        parts={k:v for k,v in geo['parts'].items() if k not in ref.EXTRA}
        assert parts==base['parts']
        return dict(geo,parts=parts)

    def merge(self,folder):
        previous,expected=parent.merge(folder)
        d=self.d
        paths=d.validate()
        record=read(plane.FILE)
        original=read(HERE/'evidence/paths.json')
        assert record['pcb_hash']==sha(release.BOARD)==original['pcb_hash']
        assert all(record[k]==v for k,v in plane.header(release.BOARD).items())
        plane.check(record['group'])
        # Reuse only a byte-identical ground description from the same outline, drills and stack.
        assert paths['copper']['GND']==original['copper']['GND']
        assert paths['revision']==record['revision'] and paths['prior']==record['prior']==sha(parent.POWER)
        ground=dict(record,pcb_hash=sha(self.POWER),net_hash=paths['copper']['GND'],
                    plane_solved_on=record['pcb_hash'])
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

    add_series=staticmethod(parent.add_series)

    @contextmanager
    def circuit(self,folder,h,mode):
        bank=runner.ref.bank
        original=bank.read
        def read_parts(item):
            return original(self.geometry if item==bank.E/'power-geometry.json'else item)
        with (patch.object(bank,'read',read_parts),
              parent.parent.load_set(folder,h,mode,self)as pair):
            yield pair
