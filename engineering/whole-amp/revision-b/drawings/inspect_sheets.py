"""Save the inspected KiCad vector sheets with their checks. Never infer an inspection from ERC."""
from pathlib import Path
import re
import json
import sys
from xml.etree import ElementTree as ET
from sources import REV,ROOT,sha

OUT=REV/'evidence'


def snapshot(tag,base,scale,notes,approve):
    proof=OUT/(tag+'-schematic.json')
    m=json.loads(proof.read_text())
    names=notes['name']
    record=OUT/(tag+'-audit.json')
    stage=base/names
    assert m['observed']['erc']==0 and m['checks']['before']==m['checks']['after']
    for name,digest in m['files'].items():
        assert sha(REV/'cad'/tag/name)==digest,(name,digest)
    archive=json.loads((OUT/'baseline.json').read_text())
    for name,digest in archive['files'].items():
        assert sha(ROOT/name)==digest
    assert len(notes['regions'])==m['observed']['sheets']
    pages=[]
    dense=[]
    for i,row in enumerate(notes['regions']):
        number=i+1
        heading=m['pages'][i-1]['heading'] if i else notes['title']
        file=(stage/names).with_suffix('.svg') if not i else next(stage.glob(f'{names}-{number:02d} *.svg'))
        target=OUT/'sheets'/f'{tag}-{number:02d}.svg'
        # Keep vector paths intact. Strip KiCad's local export time to compare repeated renders.
        svg=re.sub(r'<title>SVG Image created as .+?</title>',f'<title>{names} / {number:02d}</title>',file.read_text(),count=1)
        raw=ET.fromstring(svg)
        assert raw.tag.endswith('svg') and '<script' not in svg and 'file://' not in svg
        if approve:
            target.write_text(svg)
        else:assert svg==target.read_text(),target
        path=target.relative_to(OUT).as_posix()
        pages.append(dict(name=heading,number=number,full_page_render=path,status='PASS',sha256=sha(target)))
        width=float(raw.attrib['viewBox'].split()[2])
        x,y,r,b=row[1:]
        box=[round(v*width/scale,3) for v in [x,y,r-x,b-y]]
        area=' '.join(map(str,box))
        dense.append(dict(region=row[0],render=path+'#svgView(viewBox('+area+'))',mm=box,status='PASS'))
    result=dict(schema='schematic-visual-audit-v1',status='PASS',hardware_verified=False,source_type=notes['type'],
       adapter='KiCad 10.0.6 native schematic, embedded symbols, KiCad XML, schematic-connectivity-v1, full ERC and SVG. Inspect full sheets and magnified regions. Keep separate revision and original circuit checks.',
       authoritative_sources=notes['refs'],baseline_connectivity=m['checks']['before'],final_connectivity=m['checks']['after'],
       connectivity_result='PASS',erc_or_lint=dict(before=notes['prior'],after='No errors or warnings. All severities enabled.'),
       protected_artifacts_unchanged=True,sheets=pages,dense_crops=dense,remaining_limitations=notes['limits'],
       final_snapshot=proof.name,source_hash=sha(proof))
    if approve:record.write_text(json.dumps(result,ensure_ascii=False,indent=1)+'\n')
    else:assert result==json.loads(record.read_text())
    print(tag,len(pages),len(dense),m['checks']['report'])


if __name__=='__main__':
    base=Path(sys.argv[1])
    tag=sys.argv[2]
    notes=json.loads((REV/'drawings'/(tag+'-inspection.json')).read_text())
    # Supply --reviewed only after inspecting all renders and recording the new hashes.
    assert notes['reviewed_sha256']==sha(OUT/(tag+'-schematic.json'))
    snapshot(tag,base,notes['scale'],notes,'--reviewed' in sys.argv[3:])
