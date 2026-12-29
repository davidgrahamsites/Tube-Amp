"""Keep the two upper drawings fixed. Redirect Power copper, heat masks and the backup feed together."""
from contextlib import contextmanager
from unittest.mock import patch
from film_source import *
import film_material as layers
import film_ground as ground
import film_paths as paths
import installed_paths as parent
from installed_paths import ref,basis,stack,main,plug
import installed_cases as runner
STORE='film'
POWER=TARGET


def identities():
    inspect()
    return dict(parent.identities(),power=sha(POWER))


def stamp():
    signed=parent.stamp()
    paths_used=[Path(__file__),GEOMETRY,AUDIT,PROJECT,PINS,layers.STACK,paths.OUT,ground.PLANE,
                Path(paths.__file__),Path(layers.__file__),Path(ground.__file__),HERE/'film_source.py']
    return dict(signed,**{str(p.relative_to(L)):sha(p)for p in paths_used})


def grids(folder,h):
    record=layers.validate(folder/STORE)
    with layers.mapped():pg=stack.mesh.load(folder/STORE,'power',h)
    step=folder/parent.STORE
    with main.mode():
        main.grid.check(step)
        with main.grid.mapped():mg=stack.mesh.load(step,'main',h)
    plug.grid.verify(folder/'plug')
    with plug.grid.mapped():rg=stack.mesh.load(folder/'plug','reverb',h)
    return record,pg,mg,rg


def positions():
    geo=read(GEOMETRY)
    full=geo['parts']
    prior=read(PARENT/'revised-geometry.json')['parts']
    assert {k for k,v in full.items()if v!=prior[k]}==set(read(PINS)['moves'])
    assert full['R17']==prior['R17']and all(full[k]!=prior[k]for k in ref.EXTRA)
    for k in ref.EXTRA:
        a,b=full[k]['pads']
        pitch=runner.ref.bank.PARTS['lands'][k]['pitch_mm']
        left,right=prior[k]['pads']
        assert abs(left[2]-right[2]-pitch)<1.e-6 and left[3]==right[3]
        assert a[2]==b[2]==14.65 and abs(a[3]-b[3]-pitch)<1.e-6
        assert all(q[:2]==p[:2]and q[4:]==p[4:]for q,p in zip(full[k]['pads'],prior[k]['pads']))
    return dict(geo,parts={k:v for k,v in full.items()if k not in ref.EXTRA})


def merge(folder):
    previous,expected=basis.merge(folder)
    updated=paths.validate()
    plane=ground.confirm(read(ground.PLANE))
    extra=set(ref.SERIES)
    # Transfer prepares the original group count, then appends the two string traces.
    strip=lambda g:{k:v for k,v in g.items()if k not in extra}
    edits=strip(updated['foil'])
    source=dict(updated,changed=sorted({*edits,'GND'}))
    assert 'CTRL_RAW' not in edits
    with patch.dict(basis.BOARDS,power=TARGET):
        basis.update(folder,'power',source,plane,edits,strip(updated['ports']),paths.TABLE)
    enable=folder/'power-enable.json'
    spec=read(enable)
    assert spec['geometry_hash']==sha(PRE)
    assert updated['copper']['CTRL_RAW']==read(paths.old.OUT)['copper']['CTRL_RAW']
    basis.save(enable,dict(spec,geometry_hash=sha(TARGET)))
    expected['power'].update(updated['foil'])
    expected['power']['GND']=plane['group']
    assert all(updated['ports'][k]['sinks']==previous['ports'][k]['sinks']for k in extra)
    return updated,expected


def add_series(problem,group):
    with patch.object(ref,'TABLE',paths.TABLE):ref.add_series(problem,group)


@contextmanager
def circuit(folder,h,mode):
    bank=runner.ref.bank
    original=bank.read
    def read_parts(item):
        return original(GEOMETRY if item==bank.E/'power-geometry.json'else item)
    with (patch.object(bank,'read',read_parts),
          parent.load_set(folder,h,mode,sys.modules[__name__])as pair):
        yield pair


if __name__=='__main__':
    assert __debug__
    with circuit(Path(sys.argv[1])/'board',2.,'target')as (p,rows):
        print('film_circuit.py',p.n,len(p.t.groups),p.t.plan,list(rows),flush=True)
