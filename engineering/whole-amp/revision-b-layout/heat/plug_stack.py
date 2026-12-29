"""Build a separate stack and open the J1109 current, geometry and power files together."""
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
import sys
import shutil
import mesh
import solid
import axial
import transfer
from adapter import load_board,read,sha,dump,E,pcb
from evaluate import Problem
from runs import TRIALS

BASE=Path(__file__).resolve().parents[1]
HERE=BASE/'mating/factory'
TRIAL=HERE.parent/'evidence'
sys.path.append(str(HERE))
import replay
assert Path(replay.__file__).resolve().parent==HERE
assert replay.OUT==TRIAL and replay.SOURCE==pcb('power')
CHANGED={'D3','D4','D5','D6','J1106','J1107','R503'}


def manifest():
    deps=[replay.CHECK,replay.PATCH,HERE/'layout.json',HERE/'replay.py',HERE/'work.py',
          BASE/'native/validate.py',BASE/'heat/plug_planes.py',E/'power-geometry.json',pcb('power'),
          *[Path(m.__file__)for m in (mesh,solid,axial,transfer)]]
    return {p.name:sha(p)for p in deps}


@contextmanager
def masks(stage):
    def alternate(tag):
        assert tag=='power'
        return stage/pcb(tag).name
    with (patch.object(mesh,'E',stage),patch.object(mesh,'pcb',alternate),
          patch.object(mesh,'actual',lambda key:load_board(alternate(key)))):
        yield


def make(folder):
    stage=folder/'plug'
    stage.mkdir(exist_ok=True)
    inputs=manifest()
    with replay.build(False) as (path,check):
        assert not check['release'] and check['patch_sha256']==sha(replay.PATCH)
        assert set(check['audit']['changed'])==CHANGED
        target=stage/path.name
        shutil.copyfile(path,target)
        assert sha(target)==check['audit']['board_hash']
        replay.command([replay.KPY,'-B',BASE/'heat/plug_planes.py',target,stage/'power-audit.json'])
        geo=read(E/'power-geometry.json')
        assert geo['pcb_hash']==sha(pcb('power'))
        geo.update(unchanged_rows_from=geo['pcb_hash'],pcb_hash=sha(target),audit_hash=sha(replay.CHECK))
        geo['parts'].update(check['audit']['changed'])
        dump(stage/'power-geometry.json',geo)
    original=mesh.actual('power')
    altered=load_board(target)
    assert altered.stackup==original.stackup and not altered.stackup.defaults_used
    assert len(altered.pads())==len(original.pads())
    with masks(stage):stats=mesh.build('power',stage)
    assert stats['pcb_hash']==sha(target)
    assert inputs==manifest()
    old=read(E/'thermal-stack.json')['boards']['power']
    assert abs(stats['net_area_mm2']-old['net_area_mm2'])<.001 and stats['plate_count']==old['plate_count']
    record=dict(stats=stats,planes=read(stage/'power-audit.json')['planes'],inputs=inputs,version=mesh.version(),
                hardware_verified=False,release=False)
    dump(stage/'stack.json',record)
    return record


def verify(folder):
    stage=folder/'plug'
    target=stage/pcb('power').name
    stack=read(stage/'stack.json')
    assert stack['inputs']==manifest() and stack['version']==mesh.version()
    receipt=read(TRIAL/'thermal-inputs.json')
    assert not receipt['release'] and receipt['revision']==stack['version']
    assert receipt['source_hash']==sha(pcb('power'))
    assert receipt['inputs']['checks.json']==sha(replay.CHECK)
    assert receipt['pcb_hash']==sha(target)==stack['stats']['pcb_hash']==read(replay.CHECK)['audit']['board_hash']
    assert all(sha(TRIAL/k)==v for k,v in receipt['products'].items())
    for key,token in receipt['inputs'].items():
        if key.startswith('power-'):assert sha(E/key)==token
    geometry=read(TRIAL/'power-geometry.json')
    assert read(stage/'power-geometry.json')==geometry
    assert read(stage/'power-audit.json')['planes']==stack['planes']
    with masks(stage):assert mesh.stamp('power')==stack['stats']['key']
    return stage,target,geometry,stack


class Files:
    def __truediv__(self,name):
        path=(TRIAL if name.startswith('power-')else E)/name
        assert path.is_file(),path
        return path


@contextmanager
def circuit(folder,h,mode,trial):
    if not trial:
        yield Problem(folder,h,TRIALS[mode])
        return
    stage,target,geometry,stack=verify(folder)
    with masks(stage):grid=mesh.load(stage,'power',h)
    def material(location,tag,step):
        assert step==h and location==folder
        return grid if tag=='power' else mesh.load(location,tag,step)
    def address(path):
        return geometry if path==E/'power-geometry.json' else read(path)
    def which(tag):
        return target if tag=='power'else pcb(tag)
    base=axial.geometry
    with (patch.object(solid,'load',material),patch.object(solid,'read',address),
          patch.object(transfer,'E',Files()),patch.object(transfer,'pcb',which),
          patch.object(axial,'geometry',lambda tag:geometry['parts']if tag=='power'else base(tag))):
        yield Problem(folder,h,TRIALS[mode])
    assert stack['inputs']==manifest()


if __name__=='__main__':
    folder=Path(sys.argv[1])
    if '--check'in sys.argv:print('plug_stack.py',verify(folder)[3]['stats']['key'])
    else:print('plug_stack.py',make(folder)['stats']['key'])
