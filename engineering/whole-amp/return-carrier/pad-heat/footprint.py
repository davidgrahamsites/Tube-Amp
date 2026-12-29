"""Read the T05 surface-mount footprint and separate via list in memory. Never call its writer."""
import hashlib
import itertools
import json
from pathlib import Path
import re
import runpy
import sys
import patterns

HERE=Path(__file__).resolve().parent
DESIGN=HERE.parent/'design'
SOURCE=DESIGN/'package.py'


def inspect():
    cfg=json.loads((HERE/'options.json').read_text())
    initial=SOURCE.read_bytes()
    old=sys.dont_write_bytecode
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(DESIGN))
    try:
        mod=runpy.run_path(str(SOURCE))
        raw=mod['dap']()
        grid=list(mod['thermal_grid']())
    finally:
        sys.path.pop(0)
        sys.dont_write_bytecode=old
    assert SOURCE.read_bytes()==initial
    assert mod['BRIDGE']==cfg['ti']['url']
    pad=[line for line in raw.splitlines()if '(pad ' in line]
    center,=[q for q in pad if '"33" smd rect' in q]
    opening,=[q for q in pad if '"" smd rect' in q]
    def pair(row,tag):
        return [float(x)for x in re.search(r'\('+tag+r' ([^)]*)\)',row)[1].split()]
    assert pair(center,'at')==pair(opening,'at')==[0,0]
    assert '(layers "F.Cu")' in center and '(zone_connect 2)' in center
    assert '(layers "F.Mask" "F.Paste")' in opening
    assert pair(center,'size')==cfg['ti']['extent']
    assert pair(opening,'size')==cfg['ti']['aperture']
    # Keep component lands separate from board vias. Never open a native board.
    assert '(attr smd)' in raw and len(pad)==34
    assert all(' smd ' in q and '(drill ' not in q for q in pad)
    assert sorted(int(re.search(r'\(pad "(\d+)"',p)[1]) for p in pad if '""' not in p)==list(range(1,34))
    return verify_grid(cfg,grid,hashlib.sha256(initial).hexdigest())


def verify_grid(cfg,grid,revision):
    assert len(grid)==32 and all(len(row)==4 for row in grid)
    v=dict(patterns.layouts(cfg))['selected']
    expected={(a*x,b*y)for x,y in v['holes']for a,b in itertools.product((-1,1),repeat=2)}
    found={(x,y)for x,y,_,_ in grid}
    assert len(found)==len(grid) and found==expected
    assert all(size==v['pad'] and drill==cfg['ti']['drill']for _,_,size,drill in grid)
    cx,cy=cfg['center_mm']
    absolute=[[round(cx+x,4),round(cy+y,4)]for x,y in sorted(found)]
    g=patterns.dimensions(cfg,v)
    assert g['inside']==0
    return dict(geometry='selected',points=len(grid),inside=g['inside'],land_mm=v['pad'],
        drill_mm=cfg['ti']['drill'],footprint='surface mount',footprint_holes=0,
        via_source='design/package.py thermal_grid()',center_assumed_mm=[cx,cy],
        centers_expected_mm=absolute,via_tenting_intended=True,applied_mask_verified=False,
        native_board_checked=False,solder_process_verified=False,source_sha256=revision)


if __name__=='__main__':print(json.dumps(inspect(),indent=2))
