"""Show that earlier failed offsets still describe the current Power P1 routing.

The model path and the generated silkscreen text IDs may change. Keep all
drawing geometry, zones, hole sizes, copper and connectivity in the comparison.
"""
from references import OUT,digest
from registry import REVIEW
from pathlib import Path
from collections import Counter
import re,json,sys,hashlib

def read(name):return json.loads((OUT/(name+'.json')).read_bytes())
def normalized(path):
    text=path.read_text()
    assert text.endswith(')\n')
    groups=[]
    counts=Counter()
    # KiCad serializes complete top-level items with one leading tab.
    # Keep even the outline IDs and zone IDs. Only ignore order of complete items.
    for block in re.split(r'(?m)(?=^\t\()',text[:-2]):
        kind=block.strip().split()[0][1:]
        counts[kind]+=1
        if kind=='gr_text':
            assert re.search(r'\(layer "[FB]\.SilkS"\)',block)
            block=re.sub(r'\(uuid "[a-f0-9-]+"\)','(uuid "-")',block)
        if kind=='footprint':
            block=re.sub(r'\(model "[^"\n]+"','(model "MODEL")',block)
        groups.append(block)
    assert counts['zone'] and counts['segment'] and counts['footprint']==215
    return sorted(groups),dict(counts)
def proof(previous=None):
    old=read('placement_trials')['revised_hash']
    revised=read('power_fit')
    path=REVIEW/revised['board']
    after=digest(path)
    assert after==revised['sha256']==read('power_case')['input']
    groups,counts=normalized(path)
    body=hashlib.sha256(json.dumps(groups,ensure_ascii=False).encode()).hexdigest()
    file=OUT/'artwork.json'
    result=dict(initial=old,revised=after,normalized=body,top_level_items=counts,
        scope='Same Power P1. Compare all KiCad items except 3D file paths, independent silkscreen text IDs and top-level item order. Include zones, pads, drills, traces, vias, edge cuts, references and net assignments.',
        fabrication=False)
    if previous is not None:
        assert digest(previous)==old and previous!=path
        assert normalized(previous)==(groups,counts)
        file.write_text(json.dumps(result,sort_keys=True,indent=1)+'\n')
    assert read('artwork')==result
    print('Power P1 artwork',body[:14],{u:counts[u]for u in ['segment','via','zone','footprint','gr_text']})
if __name__=='__main__':
    assert __debug__
    args=sys.argv[1:]
    if args:assert args[0]=='--compare'and len(args)==2
    proof(Path(args[1])if args else None)
