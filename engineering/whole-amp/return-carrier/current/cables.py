"""Resolve the issued T05 board and compare the net names with the audited pins."""
from pathlib import Path
import sys
import json
import numpy as np
from itertools import combinations_with_replacement
from collections import defaultdict

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
E=ROOT/'evidence'
BOARD=ROOT/'board/T05_Return.kicad_pcb'
sys.path.insert(0,str(ROOT/'proof'))
import legs_dc as geom
from adapter import sha,settings,version,load_board
import ports
import foil
import dissipation

DRIVES={'OUTPL':'U2.23 L1.1 C13.2','OUTNL':'U2.21 L2.1 C14.2'}
HEAVY={'LO_P','LO_N','GND','BENCH_15V'}


def read(path):return json.loads(path.read_text())


def build(thin):
    b=geom.prepare(BOARD,thin)
    record=read(E/'native.json')
    assert record['board_sha256']==sha(BOARD) and record['loopviz']==version()
    named={}
    pads=defaultdict(list)
    for x in b.pads():
        if not x.number:continue
        if x.net.startswith('unconnected'):
            assert (x.ref,x.number)==('U2','16')
            continue
        k=x.net.split('/')[-1]
        assert named.setdefault(k,x.net)==x.net and k
        pads[k].append(x.ref+'.'+x.number)
    native=read(E/'pin-map.json')
    assert len(named)==30 and sum(map(len,pads.values()))==140
    assert {term:k for k,row in pads.items()for term in row}=={
       ref+'.'+num:v for ref,r in native.items()for num,v in r['pins'].items()if v}
    return b,named,pads


def save(name,doc,arrays,check):
    path=E/(name+'.json')
    pack=path.with_suffix('.npz')
    if check:
        current=read(path)
        assert current.pop('cells_sha256')==sha(pack)
        assert current.keys()==doc.keys()
        for k,v in doc.items():
            if k!='groups':assert current[k]==v,k
        assert set(current['groups'])==set(doc['groups'])
        for k,r in doc['groups'].items():
            for label,v in r.items():
                value=current['groups'][k][label]
                if label in ('terminal_ohm','residual','conservation_ohm','reciprocity_ohm'):
                    np.testing.assert_allclose(value,v,atol=1.e-9,rtol=1.e-6)
                else:assert value==json.loads(json.dumps(v)),(k,label)
        with np.load(pack,allow_pickle=False)as cache:
            assert set(cache.files)==set(arrays)
            for key,v in arrays.items():np.testing.assert_allclose(cache[key],v,atol=1.e-13,rtol=1.e-7)
    else:
        np.savez_compressed(pack,**arrays)
        doc['cells_sha256']=sha(pack)
        path.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')


def basis(paths,thin):
    return dict(board=sha(BOARD),revision=version(),thin=thin,tile_mm=.5,temperature_C=80,
        copper_um=[60,15,15,60] if thin else [70,18,18,70],plating_um=15,width_ratio=.8 if thin else 1.,
        code={p.name:sha(p) for p in map(Path,[__file__,geom.__file__,ports.__file__,foil.__file__,dissipation.__file__,*paths])},
        coordinate_rule='Sheet tile indices are absolute. Barrel x and y are absolute mm. Use floor(x / 0.5).',
        groups={},hardware_verified=False,release=False)
