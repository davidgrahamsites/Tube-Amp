"""Choose one solved copper path per saved test. Both readers use exactly the same plane resolution."""
from pathlib import Path
from paths import E,sha,read,pcb


def selected(name,files,allow_trial=False):
    f=E/(name+'-foil.json')
    src=read(f)
    files[f.name]=sha(f)
    assert src['pcb_hash']==sha(pcb(name))
    if name not in ('main','power'):return src
    plane=E/(name+'-plane.json')
    if not plane.is_file():
        if not allow_trial:raise FileNotFoundError(plane)
        return src
    fine=read(plane)
    group=fine['group']
    assert fine['tag']==name and fine['pcb_hash']==src['pcb_hash'] and fine['revision']==src['revision']
    assert fine['solver_hash']==sha(Path(__file__).resolve().parents[1]/'current/plane.py')
    assert fine['solver_comparison_relative']<1.e-6 and group['residual']<1.e-6
    assert group['full_plane'] and not group['warnings'] and group['grid_mm']==.075
    old=src['groups']['GND']
    assert all(group[k]==old[k] for k in ('source','sink','net','calculation_A','allocated'))
    files[plane.name]=sha(plane)
    src['groups']['GND']=group
    return src
