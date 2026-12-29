"""Compare both boards using the actual solver windows and the exact clipped copper."""
from dataclasses import asdict
from hashlib import sha256
from unittest.mock import patch
import sys,json
import numpy as np
import shapely as sh
import model_f as ne
from model_f import Path,read,sha,HERE,E,PREV,BOARD
TIMING=PREV.parent/'timing'
sys.path.insert(0,str(TIMING))
import copper as c
import matrix
import stress
FIELD=PREV.parent/'revision-d'/'analysis/evidence/fields.json'
OUTPUT=E/'window.json'


def prepare(native):
    with patch.object(c,'native',native):
        return c.extract()


def compare():
    a,b=prepare(ne.old),prepare(ne)
    assert a[2]==b[2]
    parent=read(FIELD)
    assert parent['board']=='T05-D' and parent['sources'][BOARD.name]==sha(ne.old.BOARD)
    assert not any(parent[k]for k in ('hardware_verified','operation_authorized','release','actual_stack_confirmed'))
    assert set(b[0])-set(a[0])=={'BIAS5','R1_TOP','AC_P','AC_N'} and set(a[0])<=set(b[0])
    # Use the field solver's original channel order. Only this label changes.
    nodes=tuple('BIAS5' if x=='MID_RAW' else x for x in c.NODES)
    selections={**matrix.CASES,**stress.TRIAL}
    assert len(selections)==25 and selections.keys()==parent['scenes'].keys()
    rows={}
    for label,(pitch,shift,medium,wide) in selections.items():
        ref=parent['scenes'][label]
        v,grid=c.grid(a,pitch,shift,wide)
        with patch.object(c,'NODES',nodes):
            w,current=c.grid(b,pitch,shift,wide)
        assert grid==current==ref['grid'] and ref['medium']==asdict(medium)
        assert not ref['release'] and not ref['physical_measurement']
        assert np.array_equal(v,w)
        box=sh.box(*grid['window_mm'])
        assert all(box.disjoint(b[0][n])for n in ('MID_RAW','R1_TOP','AC_P','AC_N'))
        assert box.intersects(b[0]['BIAS5'])
        for first,last in zip(c.NODES,nodes,strict=True):
            p=a[0][first].intersection(box)
            q=b[0][last].intersection(box)
            assert p.equals(q), (label,first,last,p.symmetric_difference(q).area)
        assert a[1].covers(box) and b[1].covers(box)
        rows[label]=dict(bounds_mm=grid['window_mm'],shape=list(v.shape),cells=v.size,
             labels_sha256=sha256(v.astype('<i2').tobytes()).hexdigest(),changed_cells=int((v!=w).sum()),
             outside_MID_RAW_mm=box.distance(b[0]['MID_RAW']),outside_J7_mm=box.distance(b[0]['R1_TOP']),BIAS5_inside_mm2=b[0]['BIAS5'].intersection(box).area)
    cases={}
    for key,values in parent['branches_pF'].items():
        cases[key]=[['BIAS5' if x=='MID_RAW' else x for x in row]for row in values]
        assert len(values)==21 and sum('BIAS5' in r for r in cases[key])==3
    assert len(cases)==30
    paths=[Path(__file__),HERE/'model_f.py',ne.PROOF/'seal.json',FIELD,BOARD,TIMING/'stress.py',TIMING/'matrix.py',TIMING/'copper.py']
    return dict(board='T05-F',reference='T05-D',source={p.name:sha(p) for p in paths},scenes=rows,channels=nodes,
       branches_pF=cases,method='Matched clipped copper and cell labels. Reuse the local T05-D solutions with U1.5 on BIAS5.',
       global_coupling_established=False,actual_stack_confirmed=False,hardware_verified=False,operation_authorized=False,release=False)


if __name__=='__main__':
    assert __debug__
    doc=compare()
    result=json.dumps(doc,allow_nan=False,separators=(',',':'))+'\n'
    if '--check' not in sys.argv:OUTPUT.write_text(result)
    assert OUTPUT.read_text()==result
    rows=list(doc['scenes'].values())
    print('window_f.py',len(rows),sum(r['cells'] for r in rows),min(r['outside_J7_mm'] for r in rows),len(doc['branches_pF']))
