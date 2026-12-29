"""Load the 8/6/4-layer fitted set and its 266 current groups in one thermal problem."""
from contextlib import contextmanager
from tempfile import TemporaryDirectory
from unittest.mock import patch
from pathlib import Path
import sys
import installed_basis as basis
import power_material as masks
from installed_basis import power,main,plug,ref,stack,read,sha,L,E,BOARDS
from board_paths import transfer
HERE=E.parent
GEO=E/'reverb-geometry.json'
STORE='mated'


def stamp():
    ids=basis.identities()
    files=[power.SOURCE,masks.FILE,masks.GEO,masks.AUDIT,power.OUT,basis.power_ground.PLANE,
           E/'main-stack.json',E/'main-paths.json',E/'main-ground.json',main.GEO,main.AUDIT,GEO,
           E/'reverb-audit.json',Path(__file__),Path(basis.__file__),Path(main.__file__),
           Path(power.__file__),Path(masks.__file__),Path(basis.power_ground.__file__)]
    assert sha(stack.WIDE)==sha(main.grid.PRE)
    assert sha(ref.NATIVE)==sha(power.PRE)
    assert read(GEO)['parts']==read(plug.E/'reverb-geometry.json')['parts']
    assert all(sha(L/k)==v for k,v in read(E/'reverb-audit.json')['inputs'].items())
    assert all(read(p)['pcb_hash']==ids[k] for k,p in [('power',masks.GEO),('main',main.GEO),('reverb',GEO)])
    return {str(v.relative_to(L)):sha(v)for v in files}


def grids(folder,h):
    assert stack.mesh is main.grid.mesh is masks.mesh is plug.grid.mesh
    stage=folder/STORE
    record=masks.verify(stage)
    with masks.mapped():pg=stack.mesh.load(stage,'power',h)
    with main.mode():
        main.grid.check(stage)
        with main.grid.mapped():mg=stack.mesh.load(stage,'main',h)
    plug.grid.verify(folder/'plug')
    with plug.grid.mapped():rg=stack.mesh.load(folder/'plug','reverb',h)
    return record,pg,mg,rg


def positions():
    geometry=read(masks.GEO)
    current=geometry['parts']
    old=read(ref.E/'power-geometry.json')['parts']
    assert set(current)==set(old)
    assert {k for k in current if current[k]!=old[k]}==set(
        'C26 C27 J1104 J1105 JC022 JC033 JP026 JP027 R220 R227 R228 R229 R803 R804'.split())
    for key in ('R803','R804'):
        a,b=current[key]['pads']
        delta=tuple(round(b[i]-a[i],6) for i in [2,3])
        assert delta=={'R803':(0.,56.),'R804':(-56.,0.)}[key]
    # R17 and the extra three bodies use unchanged footprints in feed_bodies.
    assert all(current[k]==old[k]for k in ('R17',*ref.EXTRA))
    return dict(geometry,parts={k:v for k,v in current.items()if k not in ref.EXTRA})


@contextmanager
def load_set(folder,h,mode,layout):
    h=float(h)
    origin=layout.stamp()
    full=ref.stack.control(ref.fit.KEY)
    ids=layout.identities()
    record,pg,mg,rg=layout.grids(folder,h)
    page=layout.positions()
    assert ids['power']==page['pcb_hash']==record['stats']['pcb_hash']==sha(layout.POWER)
    seen=set()
    grid=folder/layout.STORE
    oldread=stack.read
    def valid(key):
        assert key==ref.fit.KEY and ids['main']==sha(main.NATIVE)
        return dict(pcb_hash=ids['main'])
    def load_main(where,key,step):
        valid(key)
        assert where==folder and step==h
        seen.add('main')
        return mg,main.NATIVE,read(main.GEO)
    def feed(where):
        assert where==folder
        return grid,layout.POWER,page,record
    @contextmanager
    def masked(where):
        assert where==grid
        yield
    def material(where,tag,step):
        assert step==h and tag in ('power','reverb')
        assert where==(folder if tag=='reverb'else grid)
        seen.add(tag)
        return rg if tag=='reverb'else pg
    def address(path):
        if path==stack.E/GEO.name:
            seen.add('geometry')
            return oldread(GEO)
        return oldread(path)
    def which(tag):
        assert tag=='reverb'
        seen.add('board')
        return basis.REVERB
    with TemporaryDirectory(dir=folder,prefix='installed-')as root:
        temp=Path(root)
        extra,expected=layout.merge(temp)
        class Transfers:
            def __init__(self,key):valid(key)
            def __truediv__(self,name):
                path=temp/name
                assert path.is_file()
                return path
        with (plug.oriented(),patch.object(stack.mesh,'load',material),
              patch.multiple(stack,POWER=layout.POWER,read=address,pcb=which,load_main=load_main,
                  control=valid,Transfers=Transfers),
              patch.object(stack.relief,'control',feed),patch.object(stack.relief.stack,'masks',masked),
              patch.object(transfer,'split',ref.split(transfer.split)),
              stack.circuit(folder,h,mode,ref.fit.KEY)as pair):
            layout.add_series(pair[0],extra)
            assert seen=={'main','power','reverb','board','geometry'}
            controls={(o.tag,o.key):o.path['mohm'] for o in pair[0].t.groups}
            assert len(controls)==266
            for tag,rows in expected.items():
                for key,r in rows.items():
                    assert controls[tag,key]==r['mohm'],(tag,key,controls[tag,key],r['mohm'])
            yield pair
    assert not temp.exists() and full==ref.stack.control(ref.fit.KEY)
    assert layout.stamp()==origin


POWER=power.POWER
merge=basis.merge
identities=basis.identities
add_series=ref.add_series


def circuit(folder,h,mode):
    return load_set(folder,h,mode,sys.modules[__name__])


if __name__=='__main__':
    assert __debug__
    with circuit(Path(sys.argv[1])/'board',2.,'target')as (p,rows):
        print('installed_paths.py',p.n,len(p.t.groups),p.t.plan,list(rows),flush=True)
