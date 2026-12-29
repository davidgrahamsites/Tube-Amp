"""Make one disposable KiCad 10 project. Move footprints, copper and relief together."""
import re,sys,subprocess,json,tempfile
from pathlib import Path
from uuid import NAMESPACE_URL,uuid5
from copy import deepcopy
import sexpdata as sx
from place import placements,gaps,where,r
from trace import changes
from fit_native import one,children,BOARD,read,sha,footprint
V=Path(__file__).resolve().parent
L=V.parent
E=V/"evidence"
M=L/"mated-review"
LOCK="4bf7a5ee38d10ccb138a0d64a85fabec639f199164eabc7bd79aa8493522bd1b"
CLAIM=L/"feed-width/evidence/screen.json"
def uid(key):return str(uuid5(NAMESPACE_URL,"renegade/film-fit/"+str(key)))
def inputs():
    prev=read(L/"power-fit/evidence/project.json")['candidate']
    old=read(CLAIM)
    assert not old['release'] and old['candidate']==sha(M/BOARD)==LOCK
    claim={**prev,str(BOARD):LOCK}
    assert all(sha(M/k)==h and (k==str(BOARD) or prev[k]==h) for k,h in claim.items())
    return claim

def objects(src,keys):
    return re.findall(r'\n\t\((?:'+keys+r')\b.+?\n\t\)',src,re.S)

def populate(src):
    markers={}
    lands={}
    for ref,new in placements().items():
        original=footprint(src,ref)
        node=sx.loads(original)
        at=one(node,'at')
        old=(*at[1:3],at[3] if len(at)>3 else 0)
        delta=new[2]-old[2]
        at[1:]=new
        for p in children(node,'pad'):
            pat=one(p,'at')
            x,y=pat[1:3]
            if ref in ('R550','R551','R552'):
                lands[ref+"."+p[1]]=(where(old,(x,y)),where(new,(x,y)))
            pat[3:]=[((pat[3] if len(pat)>3 else 0)+delta)%360]
        for prop in children(node,'property'):
            txt=one(prop,'at')
            if prop[1]=="Reference":
                if ref.startswith("C"):txt[1:]=[-4.95,5.1,90]
                if ref.startswith("J") and new[2]==180:txt[1:]=[-5.36,-.5,90]
                if ref in ('R550','R551','R552'):txt[3:]=[90]
                if ref.startswith('R') and 508<=int(ref[1:])<=543:txt[2]=2.23 if new[2]==180 else -2.23
            else:txt[3:]=[((txt[3] if len(txt)>3 else 0)+delta)%360]
        if ref.startswith("J"):markers[where(old,(-2.25,0))]=where(new,(-2.25,0))
        src=src.replace(original,sx.dumps(node),1)
    for old in objects(src,'gr_text'):
        n=sx.loads(old)
        at=one(n,'at')
        if n[1]=='1' and tuple(at[1:3]) in markers:
            at[1:3]=markers.pop(tuple(at[1:3]))
        elif n[1].startswith('RENEGADE') or n[1].startswith('HV   /'):
            at[2]=68.7
        else:continue
        src=src.replace(old,'\n\t'+sx.dumps(n),1)
    assert not markers
    return src,lands

def cuts(src,lands):
    drafts=[]
    count=0
    for old in objects(src,'gr_line|gr_arc'):
        n=sx.loads(old)
        if one(n,'layer')[1]=='Edge.Cuts' and one(n,'start')[2] in (72.3,73.6) and one(n,'start')[1]<54:
            src=src.replace(old,'',1)
            count+=1
    assert count==8
    templates={}
    for old in objects(src,'zone'):
        if 'C12 slot' in old:
            n=sx.loads(old)
            templates[one(n,'layer')[1]]=n
            src=src.replace(old,'',1)
        elif 'C12 return clearance R55' in old:
            n=sx.loads(old)
            ref=one(n,'name')[1].split()[3]
            (x,y),(a,b)=lands[ref]
            for p in children(one(one(n,'polygon'),'pts'),'xy'):
                p[1:]=[r(p[1]+a-x),r(p[2]+b-y)]
            src=src.replace(old,'\n\t'+sx.dumps(n),1)
    assert len(templates)==2 and len(lands)==6
    for i,(a,b,y) in enumerate(gaps(),1):
        t,d=r(y-.65),r(y+.65)
        args=[('gr_line',f'(start {a} {t}) (end {b} {t})'),
              ('gr_arc',f'(start {b} {t}) (mid {r(b+.65)} {y}) (end {b} {d})'),
              ('gr_line',f'(start {b} {d}) (end {a} {d})'),
              ('gr_arc',f'(start {a} {d}) (mid {r(a-.65)} {y}) (end {a} {t})')]
        for key,coords in args:
            drafts.append(f'({key} {coords} (stroke (width 0.05) (type default)) (layer "Edge.Cuts") (uuid "{uid(coords)}"))')
        for layer,n in templates.items():
            m=deepcopy(n)
            name=f'Film slot {i} relief {layer}'
            one(m,'name')[1]=name
            one(m,'uuid')[1]=uid(name)
            for p,(x,w) in zip(children(one(one(m,'polygon'),'pts'),'xy'),[(a-2.05,y-2.05),(a-2.05,y+2.05),(b+2.05,y+2.05),(b+2.05,y-2.05)],strict=True):
                p[1:]=[r(x),r(w)]
            drafts.append(sx.dumps(m))
    k=src.index('\n\t(segment')
    return src[:k]+'\n\t'+'\n\t'.join(drafts)+src[k:]

def reroute(src):
    assert src==(M/BOARD).read_text() and sha(M/BOARD)==LOCK
    copper=changes(src)
    text,lands=populate(copper.finish())
    return cuts(text,lands)

def build(stage):
    assert stage.parent==L and stage.name.startswith(".film-fit-")
    assert not stage.is_symlink() and not any(stage.iterdir())
    for k in inputs():
        f=stage/k
        f.parent.mkdir(parents=True,exist_ok=True)
        if k==str(BOARD):f.write_text(reroute((M/BOARD).read_text()))
        else:f.write_bytes((M/k).read_bytes())
    return stage/BOARD

def refill(cli,board):
    stage=board.parent.parent
    assert stage.parent==L and stage.name.startswith(".film-fit-")
    assert subprocess.check_output([cli,"version"],text=True).strip()=="10.0.6"
    path=stage/'report.json'
    command=[cli,'pcb','drc','--severity-all','--all-track-errors','--exit-code-violations','--refill-zones',
             '--save-board','--schematic-parity','--format','json','-o',path,board]
    run=subprocess.run(command,capture_output=True,text=True)
    assert run.returncode in (0,5) and path.exists(),(run.returncode,run.stdout[-560:],run.stderr[-560:])
    d=read(path)
    assert d['included_severities']==['error','warning','exclusion']
    assert not d['ignored_checks']
    return d

def main():
    with tempfile.TemporaryDirectory(prefix='.film-fit-',dir=L) as tmp:
        board=build(Path(tmp))
        print('trial.py running full KiCad board checks',flush=True)
        d=refill(sys.argv[1],board)
        print(sha(board),flush=True)
        for k in ('violations','unconnected_items','schematic_parity'):
            print(k,len(d[k]))
            for v in d[k][:60]:
                print(v['type'],v['description'],[(x['description'],x['pos']['x'],x['pos']['y'])for x in v['items']])
if __name__=='__main__':main()

