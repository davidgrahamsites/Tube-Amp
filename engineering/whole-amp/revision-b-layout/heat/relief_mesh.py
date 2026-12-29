"""Assemble all eight layers after reducing the inner plane overlap. Keep branch solves separate."""
from pathlib import Path
import shutil
import sys
from plug_stack import BASE, E, mesh, masks, sha, read, dump, load_board, pcb

FACTORY=BASE/'clearance/factory'
sys.path.append(str(FACTORY))
import hv_build as builder
assert Path(builder.__file__).resolve().parent==FACTORY
STORE=builder.OUT


def files():
    return [Path(__file__),builder.CHECK,builder.PATCH,builder.GEO,builder.parent.CHECK,
            builder.parent.GEO,*[FACTORY/name for name in ('hv_source.py','hv_build.py','hv_plan.py','hv_native.py')],
            *[Path(BASE/'heat'/name) for name in ('plug_stack.py','mesh.py')]]


def manifest():return {str(p.relative_to(BASE)):sha(p)for p in files()}


def check(folder):
    stage=folder/'clearance'
    path=stage/pcb('power').name
    stack=read(stage/'stack.json')
    data=read(builder.CHECK)
    geometry=read(builder.GEO)
    assert stack['inputs']==manifest() and stack['version']==mesh.version()
    assert data['audit']['board_hash']==sha(path)==stack['stats']['pcb_hash']==geometry['pcb_hash']
    assert geometry['audit_hash']==sha(builder.CHECK)
    assert sha(stage/'power-geometry.json')==sha(builder.GEO)
    assert stack['planes']==read(stage/'power-audit.json')['planes']==data['audit']['copper']['planes']
    assert not data['release'] and not stack['release']
    with masks(stage):assert stack['stats']['key']==mesh.stamp('power')
    return stage,path,geometry,stack


def make(folder):
    stage=folder/'clearance'
    stage.mkdir(exist_ok=True)
    path=stage/pcb('power').name
    data=read(builder.CHECK)
    before=manifest()
    audit=data['audit']
    if not path.is_file()or sha(path)!=audit['board_hash']:
        with builder.build(False)as (target,check_data):
            assert data==check_data
            shutil.copyfile(target,path)
    assert data['source_hash']==read(builder.parent.CHECK)['audit']['board_hash']
    assert data['patch_sha256']==sha(builder.PATCH)
    assert audit['matched_positions']==212 and audit['fixed_edges']==10
    assert audit['changed_plane_areas']==[['GND','In6.Cu']]
    assert read(builder.GEO)['parts']==read(builder.parent.GEO)['parts']
    dump(stage/'power-audit.json',dict(**audit['copper'],pcb_hash=sha(path)))
    shutil.copyfile(builder.GEO,stage/'power-geometry.json')
    layout=load_board(path)
    original=mesh.actual('power')
    assert original.stackup==layout.stackup and not layout.stackup.defaults_used
    assert len(layout.pads())==len(original.pads())
    with masks(stage):stats=mesh.build('power',stage)
    baseline=read(E/'thermal-stack.json')['boards']['power']
    assert abs(stats['net_area_mm2']-baseline['net_area_mm2'])<.001
    assert stats['plate_count']==baseline['plate_count'] and before==manifest()
    dump(stage/'stack.json',dict(stats=stats,planes=audit['copper']['planes'],inputs=before,
                version=mesh.version(),release=False,hardware_verified=False))
    return check(folder)


if __name__=='__main__':
    f=Path(sys.argv[1])
    data=check(f)if '--check'in sys.argv else make(f)
    print('relief_mesh.py',data[3]['stats']['key'])
