"""Select only the changed Reverb files for one three-board thermal calculation."""
from contextlib import contextmanager
from tempfile import TemporaryDirectory
from unittest.mock import patch
from pathlib import Path
import sys,json
import board_paths as baseline
from board_paths import stack,L,read,sha,check,HOLD
import reverb_pose as view
sys.path.insert(0,str(L/'reverb-entry'))
import entry_grid as grid
from entry_grid import BOARD,A,AT,E,PRE,ROOT
COPPER=E/'thermal-paths.json'
LABEL='rear-7'
BASE_POSE=view.pose


def stamp():
    parts=read(AT)
    paths=read(COPPER)
    assert all(sha(ROOT/k)==v for k,v in parts['candidate'].items())
    assert all(sha(L/k)==v for k,v in paths['input_files'].items())
    assert sha(BOARD)==parts['readback']['board_hash']==paths['pcb_hash']
    assert sha(PRE)==paths['base']and not paths['release']
    assert set(paths['groups'])=={'GND','IN_AC','PA_RETURN_TO_MIX'}
    assert all(not q['warnings']and not q['allocated']for q in paths['groups'].values())
    return {str(k.relative_to(L)):sha(k) for k in [COPPER,AT,E/'stack.json',E/'reverb-geometry.json',
        E/'reverb-audit.json',Path(__file__),Path(grid.__file__),*map(lambda k:L/k,paths['input_files'])]}


def geometry():
    spec=BASE_POSE(LABEL)
    assert spec['rigid']and spec['origin_mm']==[9.75,11.,8.45]
    spec['origin_mm'][2]=spec['bottom_mm']=7.7
    spec['tag']='plug'
    return spec


@contextmanager
def oriented():
    pose=view.pose
    def select(tag):return geometry_base if tag==LABEL else pose(tag)
    geometry_base=geometry()
    with patch.object(view,'pose',select),view.orient(LABEL)as position:
        assert position==geometry_base
        yield position


def adapt(temp):
    paths=read(COPPER)
    f=read(A/'reverb-foil.json')
    t=read(A/'reverb-ports.json')
    assert f['pcb_hash']==t['pcb_hash']==sha(PRE)and f['revision']==t['revision']==grid.version()
    assert t['basis_file_hash']==sha(A/'reverb-ports.npz')
    assert not set(paths['groups']).intersection(t['groups'])
    for key,value in paths['groups'].items():
        original=f['groups'][key]
        assert all(value[n]==original[n]for n in ['net','source','sink','method','calculation_A'])
        f['groups'][key]=value
    for k,rec in [('foil',f),('ports',t)]:
        rec.update(unchanged_rows_from=rec['pcb_hash'],pcb_hash=sha(BOARD))
        (temp/f'reverb-{k}.json').write_text(json.dumps(rec,allow_nan=False))


@contextmanager
def circuit(folder,h,mode):
    origin=stamp()
    grid.verify(folder/'plug')
    assert grid.mesh is stack.mesh and A==stack.E
    with grid.mapped():reverb=grid.mesh.load(folder/'plug','reverb',h)
    oldload,oldread,oldpcb=stack.mesh.load,stack.read,stack.pcb
    touched=set()
    def material(where,tag,mm):
        if tag!='reverb':return oldload(where,tag,mm)
        assert where==folder and mm==h
        touched.add('grid')
        return reverb
    def address(path):
        if path==A/'reverb-geometry.json':
            touched.add('pads')
            return oldread(E/path.name)
        return oldread(path)
    def which(key):
        if key=='reverb':
            touched.add('board')
            return BOARD
        return oldpcb(key)
    with TemporaryDirectory(dir=folder,prefix='plug-paths-')as root:
        work=Path(root)
        adapt(work)
        class Transfers(stack.Transfers):
            def __truediv__(self,name):
                if name in ('reverb-ports.json','reverb-foil.json'):
                    touched.add(name)
                    return work/name
                return super().__truediv__(name)
        with (oriented(),patch.object(stack.mesh,'load',material),patch.multiple(stack,
                read=address,pcb=which,Transfers=Transfers),baseline.circuit(folder,h,mode)as pair):
            assert touched=={'grid','board','pads','reverb-ports.json','reverb-foil.json'},touched
            ids={o.key:o.path for o in pair[0].t.groups if o.tag=='reverb'}
            for k,q in read(COPPER)['groups'].items():assert ids[k]['mohm']==q['mohm']
            yield pair
    assert not work.exists()and stamp()==origin


if __name__=='__main__':
    assert __debug__
    with circuit(Path(sys.argv[1])/'board',2.,'target')as (p,rows):
        print('plug_paths.py',p.n,len(p.t.groups),p.t.plan,list(rows),flush=True)
