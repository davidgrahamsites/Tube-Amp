"""Test the shorter path below JP025. Keep the original edges, socket positions and power netlist."""
from pathlib import Path
import re,sys,json,tempfile
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
sys.path[:0]=[str(L/'ground-return'),str(L/'ladder-spacing')]
import return_trial as old
import spread_trace as spread
from return_trial import TARGET,BASE,ROOT,HOLD,sha,inspect,trial,PCB,Copper
from trial import objects,sx,one,children,footprint,r

TOP=93.65
LOW=101.27
WIDTH=1.26
Y=86.45
STRINGS={'R501':TOP,'R502':TOP,'R544':TOP,'R545':TOP,
         'R546':LOW,'R547':LOW,'R548':LOW,'R549':LOW}
STACK=('In1','In2','In4','In5','In6')


def place(src):
    moves={}
    for ref,y in STRINGS.items():
        old=footprint(src,ref)
        assert src.count(old)==1
        part=sx.loads(old)
        at=one(part,'at')
        assert at[2]==(91.15 if y==TOP else 100.5)
        moves[ref]=[at[2],y]
        at[2]=y
        src=src.replace(old,sx.dumps(part),1)
    delta=r((LOW+TOP)/2-95.825)
    assert LOW-TOP-1.8>5.8 and 108-LOW-.9>=5.8
    marks=0
    for old in objects(src,'gr_line|gr_arc'):
        t=sx.loads(old)
        x,y=one(t,'start')[1:3]
        if one(t,'layer')[1]=='Edge.Cuts'and 166<x<218 and 95<y<97:
            for field in ('start','mid','end'):
                for q in children(t,field):q[2]=r(q[2]+delta)
            src=src.replace(old,'\n\t'+sx.dumps(t),1);marks+=1
    assert marks==12,marks
    relief=0
    for old in objects(src,'zone'):
        if 'Film slot 'not in old:continue
        t=sx.loads(old)
        pts=children(one(one(t,'polygon'),'pts'),'xy')
        if min(p[1]for p in pts)>150:
            for q in pts:q[2]=r(q[2]+delta)
            src=src.replace(old,'\n\t'+sx.dumps(t),1);relief+=1
    assert relief==6,relief
    return src,moves


def format_tracks(src):
    # The parent writer inserts each new segment on one line. Delimit it for the next pass.
    return re.sub(r'(?m)^(\t\(segment .+\))\)$',r'\1\n\t)',src)


def feeds(src):
    c=Copper(src)
    for (net,layer,a),group in c.sections.items():
        if not net.startswith('BLEED_'):continue
        assert layer=='F.Cu' and net[-1] in '123'
        for item,b in group:
            assert a[1]==b[1] and a[1] in (91.15,100.5)
            y=TOP if a[1]==91.15 else LOW
            c.drop(net,'F',(*a,*b))
            c.add(net,'F',.5,(a[0],y),(b[0],y))
    assert len(c.removed)==6
    c.drop('B_RAW','In3',(170.5,83.78,163.13,91.15),(163.13,91.15,157.88,91.15),(157.88,91.15,157.88,100.5))
    c.add('B_RAW','In3',.9,(170.5,83.78),(r(170.5+83.78-TOP),TOP),(157.88,TOP),(157.88,LOW))
    c.drop('GND','In1',(225.98,95.5,225.98,91.15),(225.98,91.15,222.375,87.545),(225.98,100.5,225.98,95.5))
    c.add('GND','In1',.35,(225.98,LOW),(225.98,95.5),(225.98,TOP),(225.98,91.15),(222.375,87.545))
    return c.finish()


def bus(src,w=WIDTH,y=Y):
    c=Copper(src)
    path=[(147.1,93.78),(r(147.1+93.78-y),y),(174.,y),(184.67,r(y-10.67)),(184.67,66.50126)]
    for l in STACK:c.add('GND',l,w,*path)
    return c.finish(),path


def route(src):
    src,edits=spread.wider(src)
    src,moves=place(src)
    src,line=bus(format_tracks(feeds(format_tracks(src))))
    return src,dict(moves=moves,width_mm=WIDTH,points_mm=line,divider=edits,layers=STACK)


def issue(where):
    _,record=inspect()
    assert sha(TARGET)==BASE
    for key,value in record['candidate'].items():
        path=where/key
        path.parent.mkdir(parents=True,exist_ok=True)
        if key==str(PCB):
            text,features=route(TARGET.read_text())
            path.write_text(text)
        else:
            path.write_bytes((ROOT/key).read_bytes())
            assert sha(path)==value
    return where/PCB,features


def run(cli,model):
    with tempfile.TemporaryDirectory(prefix='.film-fit-',dir=L)as tmp:
        path,info=issue(Path(tmp))
        first=sha(path)
        report=trial.refill(cli,path)
        issues=sum((report[k]for k in ('violations','unconnected_items','schematic_parity')),[])
        print('direct_trial.py',first,sha(path),'issues',len(issues),flush=True)
        for v in issues[:24]:
            print(v['type'],v['description'],[(x['description'],x['pos']['x'],x['pos']['y'])for x in v['items']])
        assert not issues
        dest=model/'board/direct'/path.name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(path.read_bytes())
        report=dict(**info,prior=BASE,before=first,pcb_hash=sha(dest),**HOLD,
            inputs={str(f.relative_to(L)):sha(f)for f in [Path(__file__),Path(old.__file__),Path(spread.__file__),
                    L/'ladder-spacing/pitch.py',Path(trial.__file__),L/'power-fit/fit_native.py']})
        (E/'route.json').write_text(json.dumps(report,indent=1,sort_keys=True)+'\n')


if __name__=='__main__':
    assert __debug__
    run(sys.argv[1],Path(sys.argv[2]))
