"""Measure every T05-G land before placing components. Use native KiCad Python."""
from pathlib import Path
from unittest.mock import patch
import sys,json
from intent_g import target,HERE
import native

def run(home):
    rows,refs=target()
    family={r:p['footprint']for r,p in rows.items()}
    with patch.object(native.shapes,'load_fp',native.loader(home)):
        library={k:native.shapes.shape(k)for k in sorted(set(family.values()))}
    pads=0
    total=0.
    for ref,key in family.items():
        q=library[key]
        numbers=[p[0]for p in q['pads']if p[0]]
        assert set(numbers)==set(rows[ref]['pins']),(ref,numbers)
        x,y,u,v=q['court']or q['box']
        total+=(u-x)*(v-y)
        pads+=len(numbers)
    out=dict(refs=family,mapping=refs,library=library,rows=rows,area_mm2=total,physical_numbered=pads)
    (home/'fit.json').write_text(json.dumps(out,ensure_ascii=False,indent=1)+'\n')
    print('measure_g.py',len(rows),len(library),'footprints',pads,'pads',round(total,2),'mm2')
    for k,q in library.items():
        print(k,q['court'],len(q['pads']))

if __name__=='__main__':
    home=Path(sys.argv[1]).resolve()
    assert __debug__ and home.name=='carrier-g'and HERE.parents[3]not in home.parents
    run(home)
