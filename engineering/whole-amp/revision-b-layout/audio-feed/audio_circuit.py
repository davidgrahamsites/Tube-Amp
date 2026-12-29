"""Rebuild the installed heat circuit with one wider feed. Carry forward only signed unchanged copper."""
from audio_paths import *
import audio_material as layers
import direct_circuit as prior
from direct_circuit import basis,ref,runner,stack,main,plug
import gc
from return_cases import run


class Layout(prior.Layout):
    def __init__(self,root):
        self.original=prior.Layout(root)
        self.d=d=Audio(root)
        self.STORE=d.name
        self.POWER=d.board
        self.geometry=E/'power-geometry.json'

    def stamp(self):
        d=self.d
        files=[Path(__file__),self.geometry,d.doc,d.out,d.table,d.e/'stack.json',E/'power-audit.json',
               Path(layers.__file__),HERE/'audio_paths.py',HERE/'audio_readback.py']
        return dict(self.original.stamp(),**{str(f.relative_to(L)):sha(f)for f in files})

    def grids(self,folder,h):
        d=self.d
        assert d.folder==folder/d.name
        record=layers.validate(d)
        with layers.mapped(d):pg=stack.mesh.load(d.folder,'power',h)
        step=folder/prior.parent.parent.STORE
        with main.mode():
            main.grid.check(step)
            with main.grid.mapped():mg=stack.mesh.load(step,'main',h)
        plug.grid.verify(folder/'plug')
        with plug.grid.mapped():rg=stack.mesh.load(folder/'plug','reverb',h)
        return record,pg,mg,rg

    def positions(self):
        control=self.original.positions()
        geo=read(self.geometry)
        assert geo['parts']==read(self.original.geometry)['parts']
        return dict(geo,parts=control['parts'])

    def merge(self,folder):
        extra,expected=self.original.merge(folder)
        d=self.d
        paths=d.validate()
        base=read(BEFORE)
        plane=read(folder/'power-plane.json')
        assert paths['revision']==plane['revision']==base['revision']
        assert paths['prior']==plane['pcb_hash']==base['pcb_hash']==sha(PRIOR)==sha(self.original.POWER)
        assert paths['changed']==['+15V']and set(paths['foil'])=={'+15V'}
        assert base['copper']['GND']==paths['copper']['GND']==plane['net_hash']
        inherited=dict(plane,pcb_hash=sha(d.board),plane_solved_on=plane['pcb_hash'])
        with patch.dict(basis.BOARDS,power=d.board):
            basis.update(folder,'power',paths,inherited,paths['foil'],paths['ports'],d.table)
        enable=folder/'power-enable.json'
        spec=read(enable)
        assert spec['geometry_hash']==sha(PRIOR)
        assert paths['copper']['CTRL_RAW']==base['copper']['CTRL_RAW']
        basis.save(enable,dict(spec,geometry_hash=sha(d.board)))
        expected['power'].update(paths['foil'])
        return extra,expected


if __name__=='__main__':
    assert __debug__
    base=Path(sys.argv[1])
    trial=Layout(base)
    for key in sys.argv[2:]:
        if key.startswith('--'):continue
        run(base/'board',trial,key,'--check'in sys.argv,'--pilot'in sys.argv)
        gc.collect()
