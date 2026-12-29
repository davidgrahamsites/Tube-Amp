"""Map the study onto physical paths. This does not approve a pinout."""
from collections import Counter
import csv,io,json,itertools,sys,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
REVIEW=HERE.parent
E=REVIEW/'evidence'
W=REVIEW.parents[1]
LOOM=W/'mechanical/compact/loom/evidence'
HEADERS=REVIEW.parent/'build-review/evidence/contacts.csv'
PANEL=W/'revision-b/evidence/panel-ends.csv'
RULES=HERE/'boundaries.tsv'
FIX={'AC':2,'DC1':1,'DC2':1,'PE':1,'FG':1,'heater12':2,'heater34':2}
ALIAS={'H1':'heat6','H2':'filament6','H3':'filament5'}
def table(f,delimiter=','):
    return list(csv.DictReader(f.open(encoding='utf-8-sig'),delimiter=delimiter))
def lines():
    earlier=json.loads((LOOM/'branches.json').read_bytes())['links']
    view=json.loads((LOOM/'loom.js').read_text().split('=',1)[1].rstrip(';\n'))['wires']
    assert set(view)-set(earlier)==set(FIX)|set(ALIAS) and set(earlier)-set(view)==set(ALIAS.values())
    assert len(view)==154 and len(earlier)==147
    raw={}
    for name,v in view.items():
        k=ALIAS.get(name,name)
        group=earlier.get(k)
        count=group['leads'] if group else FIX[name]
        src,dst=v['ends']
        raw[name]=dict(path=name,original=k,cores=count,start=src,end=dst,earlier_mm=v['mm'],paired=bool(group and group['individual_mm'] is None),board_ends=0 if not group else sum(bool(x['pins'])for x in group['sides']))
    return raw
def classification(original,groups):
    linked={};ids=set();result=[]
    for group in groups:
        n=group['id']; ids.add(n)
        assert group['kind']in ['copper','dock','harness','bond']
        for name in group['routes'].split():
            assert name in original and name not in linked,(n,name)
            linked[name]=n
            result.append({**original[name],**{k:group[k]for k in ['id','kind','title']},'use_for_cutting':'NO'})
    assert len(ids)==len(groups)and set(linked)==set(original),sorted(set(original)-set(linked))
    return result
def total(rows):
    return dict(paths=len(rows),cores=sum(x['cores'] for x in rows),former_mm=round(sum(x['earlier_mm'] for x in rows),3))
def plugs():
    rows=table(HEADERS)
    refs={a['header']:a for a in rows}
    pairs={tuple(sorted([a,b]))for a,v in refs.items()for b in v['other_possible_headers'].split()}
    assert len(rows)==182 and len(refs)==57 and len(pairs)==146
    assert pairs=={(a,b)for a,b in itertools.combinations(sorted(refs),2)if refs[a]['mate']==refs[b]['mate']}
    assert ('J1101','J1102') in pairs
    pots=set('J101'+str(k) for k in range(1,10))
    targets=[a for a in rows if a['header'] in pots and a['net']!='EMPTY']
    assert len(targets)==27
    lost=[(a,b)for a,b in pairs if {a,b}&pots]
    subset=[(a,b) for a,b in lost if {a,b}<=pots]
    assert len(subset)==28 and len(lost)==30
    return dict(headers=len(refs),pairs=len(pairs),panel_pairs=len(subset),touching_control=len(lost),remaining=len(pairs)-len(lost))
def compute():
    original=lines();groups=table(RULES,'\t')
    rows=classification(original,groups)
    stats={k:total([x for x in rows if x['kind']==k]) for k in ['copper','dock','harness','bond']}
    retired=[x for x in rows if x['kind']in ['copper','dock']]
    retained=[x for x in rows if x not in retired]
    assert total(rows)['cores']==329
    groups=[{**r,**total([x for x in rows if x['id']==r['id']])}for r in groups]
    all_inputs=[LOOM/'branches.json',LOOM/'loom.js',HEADERS,PANEL,RULES]
    hashes={str(p.relative_to(W)):hashlib.sha256(p.read_bytes()).hexdigest()for p in all_inputs}
    info=dict(scope='Topology comparison, not installed or routed',full=total(rows),proposed=total(retired),
            left=total(retained),kinds=stats,groups=groups,prior_plugs=plugs(),inputs=hashes,
            interpretation='AC counts L and N. FG and PE are separate. Cable shields use the original project lead count. The two socket links on V3 and V4 are outside the original route list. Units are modeled segments, not independent nets or cut quantities.',
            production=False,assembly=False,hardware=False,cut_list=False)
    return info,rows
def save(info,rows,write):
    sheet=io.StringIO()
    w=csv.DictWriter(sheet,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    for name,data in [('allocation.json',json.dumps(info,indent=1,ensure_ascii=False)+'\n'),('routes.csv',sheet.getvalue())]:
        path=E/name
        if write:path.write_text(data)
        assert path.read_text()==data
if __name__=='__main__':
    assert __debug__
    info,rows=compute()
    save(info,rows,sys.argv[1:]==['--save'])
    print({k:info[k]for k in ['full','proposed','left','kinds','prior_plugs']})
