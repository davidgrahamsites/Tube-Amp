"""Bounded case shapes for the original library positions. Source tables and B-revision CAD stay separate."""
from pathlib import Path
from collections import defaultdict
import json
HERE=Path(__file__).resolve().parent
DRAW=HERE.parent/'drawings'
def schedule():
    return json.loads((DRAW/'case_sizes.json').read_bytes())
def binding():
    return {pn:name for name,s in schedule().items()for pn in s['documents']}
def documents():
    archive=json.loads((DRAW/'receipts.json').read_bytes())
    result={}
    for case,v in schedule().items():
        for part,(k,num)in v['documents'].items():
            a=archive[k].copy()
            if num:
                assert num<=a.get('pages',num)
                if 'url'in a:a['url']=a['url'].split('#')[0]+f'#page={num}'
                a['page']=num
            result['case/'+part]=a
    return result
def profiles():
    result={}
    for case,v in schedule().items():
        x,y,z=v['body']
        result[case]=dict(x=x,y=y,z=z,lead=v['lead'],pitch=v['pitch'],stand=v['stand'],
           source=['case/'+n for n in v['documents']],basis=v['basis'],style=v['style'],step=case+'.step',
           note=v['note'],fit='seat',span=v['span'],part_pitch=case=='Diodes_SOT23',foot=v['foot'],gauge=v['gauge'])
    return result
