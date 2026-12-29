"""Pair the filled copper trial with its independent current and geometry receipts."""
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
import shutil
import sys
import plug_stack as base
from plug_stack import BASE, E, mesh, masks, sha, read, dump, load_board, pcb

FACTORY=BASE/'spread/factory'
sys.path.append(str(FACTORY))
import spread_build as maker
assert Path(maker.__file__).resolve().parent==FACTORY
OUT=maker.OUT
RECORD=OUT/'thermal-inputs.json'


def files():
    return [Path(__file__),maker.CHECK,maker.PATCH,maker.GEO,RECORD,
            *[FACTORY/q for q in ('spread_plan.py','spread_build.py','spread_native.py','spread_transfer.py')]]


def manifest():
    return dict(mating=original(),spread={str(p.relative_to(BASE)):sha(p)for p in files()})


original=base.manifest


def make(folder):
    stage=folder/'spread'
    stage.mkdir(exist_ok=True)
    target=stage/pcb('power').name
    receipt=read(maker.CHECK)
    inputs=manifest()
    if not target.exists() or sha(target)!=receipt['audit']['board_hash']:
        with maker.build(False)as (trial,check):
            assert receipt==check
            shutil.copyfile(trial,target)
    audit=receipt['audit']
    assert not receipt['release'] and receipt['patch_sha256']==sha(maker.PATCH)
    assert sha(target)==audit['board_hash'] and audit['all_parts_equal_to_plug']
    assert audit['edges_unchanged'] and audit['vias_equal_to_plug']
    dump(stage/'power-audit.json',dict(**audit['copper'],pcb_hash=sha(target)))
    shutil.copyfile(maker.GEO,stage/'power-geometry.json')
    board=load_board(target)
    old=mesh.actual('power')
    assert board.stackup==old.stackup and not board.stackup.defaults_used
    assert len(board.pads())==len(old.pads())
    with masks(stage):stats=mesh.build('power',stage)
    baseline=read(E/'thermal-stack.json')['boards']['power']
    assert abs(stats['net_area_mm2']-baseline['net_area_mm2'])<.001
    assert stats['plate_count']==baseline['plate_count'] and inputs==manifest()
    data=dict(stats=stats,planes=audit['copper']['planes'],inputs=inputs,version=mesh.version(),
              hardware_verified=False,release=False)
    dump(stage/'stack.json',data)
    return verify(folder)[3]


def verify(folder):
    stage=folder/'spread'
    target=stage/pcb('power').name
    receipt=read(RECORD)
    stack=read(stage/'stack.json')
    check=read(maker.CHECK)
    geometry=read(maker.GEO)
    assert receipt['source_hash']==sha(pcb('power'))
    assert stack['inputs']==manifest() and receipt['revision']==stack['version']==mesh.version()
    assert not receipt['release'] and not stack['release'] and not check['release']
    assert receipt['pcb_hash']==geometry['pcb_hash']==sha(target)==check['audit']['board_hash']==stack['stats']['pcb_hash']
    assert geometry['audit_hash']==sha(maker.CHECK)
    assert sha(stage/'power-geometry.json')==sha(maker.GEO)
    assert stack['planes']==read(stage/'power-audit.json')['planes']==check['audit']['copper']['planes']
    assert all(sha(OUT/k)==v for k,v in receipt['products'].items())
    for k,v in receipt['inputs'].items():
        if k.startswith('power-'):assert sha(E/k)==v
    with masks(stage):assert mesh.stamp('power')==stack['stats']['key']
    return stage,target,geometry,stack


@contextmanager
def circuit(folder,h,mode):
    with (patch.object(base,'verify',verify),patch.object(base,'manifest',manifest),
          patch.object(base,'TRIAL',OUT),base.circuit(folder,h,mode,True)as model):
        yield model


if __name__=='__main__':
    dest=Path(sys.argv[1])
    a=verify(dest)[3]if '--check'in sys.argv else make(dest)
    print('spread_stack.py',a['stats']['key'])
