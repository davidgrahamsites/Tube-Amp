"""Serve the domestic identity list and mating checks. Preserve part number text and empty poles."""
from pathlib import Path
from collections import Counter
import csv
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'capture'))
from paths import E,sha,read


def table(name):
    with (E/name).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))


def export():
    meta=read(E/'b1-plugs.json')
    assert not meta['approved'] and not meta['ordered'] and not meta['release']
    for f,h in meta['results'].items():assert sha(E/f)==h
    board=table('b1-positions.csv')
    chain=meta['plugs']
    units=table('b1-china.csv')
    fields={r['mpn']:dict(**r,locations=[]) for r in units}
    assert len(fields)==len(units)==meta['identities']
    for r in board:
        if not r['mpn']:continue
        q=fields[r['mpn']]
        q['locations'].append([r['board'],r['ref'],'placed',r['value'],1])
    for r in chain:
        q=fields[r['mate']]
        q['locations'].append([r['board'],r['ref'],'mate',r['role'],1])
        if r['terminal']:
            assert r['contacts']==sum(bool(v['net']) for v in r['positions'])
            fields[r['terminal']]['locations'].append([r['board'],r['ref'],'crimp',r['role'],r['contacts']])
    for q in fields.values():
        total=Counter()
        for _,_,role,_,n in q['locations']:total[role]+=n
        assert sum(total.values())==int(q['total'])>0
        assert [total[k] for k in ('placed','mate','crimp')]==[int(q[k]) for k in ('board_pcs','mate_pcs','crimps')]
        assert all(q[k].startswith('https://') for k in ('search','mainland') if q[k])
        assert q['approved']=='0'
    assert len(board)==444 and len(chain)==57 and len(fields)==185
    assert len(meta['pairs'])==146 and 429+57+78==sum(int(t['total']) for t in units)
    out=dict(entries=list(fields.values()),plugs=chain,pairs=meta['pairs'],release=False,
             inputs={**meta['results'],'b1-plugs.json':sha(E/'b1-plugs.json')},reader=sha(Path(__file__)))
    (E/'kit.js').write_text('window.B1_KIT='+json.dumps(out,ensure_ascii=False,allow_nan=False,separators=(',',':'))+';\n')
    print('kit.py',len(fields),'numbers',sum(bool(q['mainland']) for q in units),'identities',len(chain),'mates')


if __name__=='__main__':export()
