"""Compare each fitted PCB against its XML, previous pin map, separate harness and tool files."""
import csv,re
from collections import Counter
from xml.etree import ElementTree as X
from native_jobs import *
from fabrication import compare,constraints
OLD=L.parent/'revision-b/evidence'
def table(f):return list(csv.DictReader(f.open(encoding='utf-8-sig')))
def put(name,rows,check):
    from io import StringIO
    s=StringIO();out=csv.DictWriter(s,fieldnames=list(rows[0]),lineterminator='\n')
    out.writeheader();out.writerows(rows)
    p=E/name
    if check:assert p.read_text()==s.getvalue(),name
    else:p.write_text(s.getvalue())
def write(name,obj,check):
    p=E/name
    text=json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)+'\n'
    if check:assert p.read_text()==text,name
    else:p.write_text(text)
def analyze(b,d,root,strict):
    folder=root/b
    x=X.parse(folder/'pins.xml')
    er=read(folder/'erc.json');dr=read(folder/'drc.json')
    assert not any(s['violations']for s in er['sheets'])
    assert not any(dr[k]for k in ('ignored_checks','violations','unconnected_items','schematic_parity'))
    assert all(set(o['included_severities'])=={'warning','error','exclusion'}for o in (er,dr))
    assert set(v['key']for v in er['ignored_checks'])==set(strict['enabled'])
    assert len(er['sheets'])==strict['sheets']
    refs={c.get('ref'):c for c in x.findall('components/comp')}
    board=d['parts']
    excluded={r for r,c in refs.items()if c.find("property[@name='exclude_from_board']")is not None}
    assert set(refs)-excluded==set(board)
    nets={n.get('name'):[(v.get('ref'),v.get('pin'))for v in n.findall('node')]for n in x.findall('nets/net')}
    clean=lambda s:''if s.startswith('unconnected-')else s
    pins={(r,k):clean(n)for n,ends in nets.items()for r,k in ends if r in board}
    data={(r,k):clean(n) for r,row in board.items() for k,n in row['pins'].items()}
    assert pins==data,(b,list(set(data.items())^set(pins.items()))[:6])
    previous=read(L/('evidence/'+b+'-source.json'))['positions']
    for r,q in previous.items():
        for k,n in q['pins'].items():assert pins[r,k]==n
    for r,q in board.items():
        assert refs[r].findtext('footprint')==q['footprint'] and refs[r].findtext('value')==q['value']
    if b=='main':
        for left,right in [('R21','R146'),('R22','R145')]:
            assert board[left]==board[right] and board[left]['value']=='200k'
    if b=='power':
        path=['B_PRE','/04    Screen and preamp filters/EARLY_A','/04    Screen and preamp filters/EARLY_B','B_EARLY']
        assert [len(nets[n])for n in path[1:3]]==[2,2]
        for j in range(3):
            r='R'+str(550+j)
            assert board[r]['value']=='1M'and [pins[r,k]for k in '12']==path[j:j+2]
    audit=[]
    for issue in strict['issues']:
        msg=issue['items'][0]['description']
        if issue['type']=='footprint_filter':
            ref=msg.split()[1]
            assert ref in excluded
            action='External part' if refs[ref].find("property[@name='exclude_from_bom']")is None else 'Schematic marker'
            note='No board footprint'
        else:
            assert issue['type']=='single_global_label'
            ref=msg.split("'")[1]
            assert len(nets[ref])>=2
            note=' '.join(r+'.'+k for r,k in nets[ref])
            if any(r in board for r,k in nets[ref]):
                action='One global label. Check pin group.'
            else:
                assert b=='main' and ref=='DAMP' and set(nets[ref])=={('C151','1'),('R151','2')}
                action='External damper junction. Do not route on Main.'
        audit.append(dict(board=b,page=issue['page'],warning=issue['type'],item=ref,review=action,connections=note))
    obj=dict(version=dr['kicad_version'],sheets=len(er['sheets']),parts=len(board),excluded=len(excluded),
        pins=len(pins),open_pins=sum(not n for n in pins.values()),old_pins=sum(len(q['pins'])for q in previous.values()),
        layers=d['layers'],rules=constraints(b,d),drill=compare(folder/'drl',d),extra=Counter(r['warning']for r in audit),
        drc=0,parity=0,unconnected=0,standard_erc=0,extra_checks=strict['enabled'])
    return obj,audit
def run(root,geo,check):
    receipt_data=receipt()
    assert all(digest(BASE/n)==h for n,h in receipt_data['candidate'].items())
    assert len(receipt_data['candidate'])==109
    summary={}; findings=[]
    for b in BOARDS:
        q,rows=analyze(b,geo[b],root,read(E/'strict.json')[b])
        summary[b]=q; findings+=rows
        print(b,q['parts'],q['pins'],q['open_pins'],q['drill'],q['extra'])
    assert len(findings)==200
    put('warnings.csv',findings,check)
    write('boards.json',dict(boards=summary,source=digest(L/'installed-heat/evidence/revised.json'),files=109,hardware_verified=False,release=False),check)
