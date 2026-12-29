"""Select the checked KiCad set, signed port solver and output names for the display exporters."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
sys.path[:0]=[str(L/'installed-heat'),str(L/'film-heat')]
import installed_cases as engine
import installed_paths as mated
from installed_paths import plug,ref,stack,basis
from installed_cases import read,sha,HOLD
import review_can_ports as ports
TAGS=ports.plan.TAGS
NAMES=dict(power='Power and Control',main='Main',reverb='Reverb')


def select(source):
    if source=='film':
        import film_circuit as project
        power=project.GEOMETRY
    else:
        assert source=='mated'
        project=mated
        power=mated.masks.GEO
    geo={'main':mated.main.GEO,'power':power,'reverb':mated.GEO}
    files=dict(basis.BOARDS,power=project.POWER)
    ids=project.identities()
    assert project.STORE==source
    assert all(ids[k]==sha(files[k])==read(geo[k])['pcb_hash']for k in NAMES)
    return project,files,geo


def save(path,obj,verify,variable=None):
    content=json.dumps(obj,allow_nan=False,separators=(',',':'),ensure_ascii=False,sort_keys=True)
    if variable:content='window.'+variable+'='+content+';'
    raw=(content+'\n').encode('utf8')
    if not verify:
        temp=path.with_suffix('.part')
        temp.write_bytes(raw)
        temp.replace(path)
    assert path.read_bytes()==raw,path
