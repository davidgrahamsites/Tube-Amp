"""Package the reciprocal fixed-cooling transfer matrix for the heat calculation page."""
from pathlib import Path
from base64 import b64encode
import json
import sys
import numpy as np

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'heat'))
from positions import E,read,sha,positions,pcb,NAMES


def export():
    src=E/'thermal-responses.json'
    table=read(src)
    assert table['source_count']==len(table['rows'])==430 and table['grid_mm']==1
    assert not any(table.get(k) for k in ('hardware_verified','release','test_only'))
    assert table['case']['identifier']=='target'
    for k,v in table['inputs'].items():assert v==sha(E/k if k.endswith('.json') else ROOT.parent/'heat'/k)
    sources=[r['ref'] for r in table['rows']]
    lookup={r['ref']:r for r in positions().values() if r['kind']!='mount'}
    assert set(sources)==set(lookup)
    idx=[]
    matrix=np.array([r['lands_K_W'] for r in table['rows']])
    reciprocal=matrix.copy()
    for i,r in enumerate(table['rows']):
        name=sources[i]
        part=lookup[name]
        assert r['tag']==part['board'] and table['order'][i]==[part['board'],name]
        wrapper=dict(ref=name,board=part['board'],sheet=' '.join(part['circuit'].split()),value=part['value'],
                     chip=r['chip_K_W'],at=r['heat_at'],sink=r['sink_K_W'])
        idx.append(wrapper)
        if r['heat_at']=='junction':reciprocal[:,i]=[q['chip_K_W'][name] for q in table['rows']]
    error=float(max(abs(reciprocal-reciprocal.T).ravel()))
    assert error<1.e-5 and abs(table['reciprocal_error_K_W']-error)<1.e-12
    assert matrix.shape==(430,430) and matrix.min()>-1.e-6
    packed=matrix.astype('<f4')
    assert np.max(abs(packed.astype(float)-matrix))<2.e-5
    out=dict(inputs={p.name:sha(p) for p in [Path(__file__),src,E/'b1-positions.csv',*[pcb(k) for k in NAMES]]},
             order=idx,data=b64encode(packed.tobytes()).decode('ascii'),condition=table['case'],release=False,
             hardware_verified=False,error_K_W=error)
    f=E/'transfer-table.js'
    f.write_text('window.B1_COUPLING='+json.dumps(out,separators=(',',':'),allow_nan=False,ensure_ascii=False)+';\n')
    print('source_data.py',len(idx),matrix.size,error,f.stat().st_size)


if __name__=='__main__':export()
