"""Move only the low row group and its clearance slots. Retain the high-voltage section and ground via."""
from pathlib import Path
from collections import Counter
import sys,json,tempfile
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
sys.path.insert(0,str(L/'ground-return'))
import return_trial as ret
from return_trial import sha,inspect,trial,PCB,HOLD
from trial import one,children,sx,objects,footprint,r
from place import LADDER,MID,gaps
BASE='d07216f255a52336c74c0ee3000f26df7e9037c436efb41e0d265824c2b44ea1'
ROWS=[103.,111.6,120.2]


def update(src,rows):
    original=gaps()
    assert LADDER==[101.8,109.15,116.5]and len(rows)==3 and len(original)==17
    shifts={old:r(new-old)for old,new in zip(LADDER,rows)}
    level=[MID,*rows]
    offsets={y:r((level[i]+level[i+1])/2-y)for i,y in enumerate(sorted({q[2]for q in original if q[1]<120}))}
    assert len(offsets)==3
    def change(old,obj):
        nonlocal src
        assert src.count(old)==1
        src=src.replace(old,('\n\t'if old.startswith('\n')else'')+sx.dumps(obj),1)
    moves={}
    for i in range(520,544):
        ref='R'+str(i)
        old=footprint(src,ref)
        part=sx.loads(old)
        loc=one(part,'at')
        before=loc[2]
        loc[2]=r(before+shifts[before])
        moves[ref]=[before,loc[2]]
        change(old,part)
    # Preserve the original angle on each 45-degree approach to the ground side.
    tracks=Counter()
    for old in objects(src,'segment'):
        if not any(str(y)+')'in old for y in LADDER)and '"GND"'not in old:continue
        t=sx.loads(old)
        net=one(t,'net')[1]
        if net not in ('HREF','GND','B_PRE')and not net.startswith('HTR_'):continue
        points=one(t,'start'),one(t,'end')
        edited=False
        for p in points:
            if p[1]>123:continue
            if p[2]in shifts:
                p[2]=r(p[2]+shifts[p[2]])
                edited=True
            elif net=='GND'and tuple(p[1:])in [(122.3,97.5),(1.32,98)]:
                p[2]=r(p[2]+shifts[101.8])
                edited=True
        if edited:
            a,b=[r(abs(x-y))for x,y in zip(*[p[1:]for p in points])]
            assert (not a or not b or a==b)and a+b>0,(points,net)
            tracks[net]+=1
            change(old,t)
    counts=Counter()
    for old in objects(src,'gr_line|gr_arc'):
        t=sx.loads(old)
        if one(t,'layer')[1]!='Edge.Cuts':continue
        p=one(t,'start')
        if p[1]>120:continue
        centers=[y for y in offsets if abs(abs(p[2]-y)-.65)<1.e-6]
        if not centers:continue
        y,=centers
        for field in ('start','mid','end'):
            for q in children(t,field):q[2]=r(q[2]+offsets[y])
        counts['edges']+=1
        change(old,t)
    for old in objects(src,'zone'):
        if 'Film slot ' not in old:continue
        t=sx.loads(old)
        n=int(one(t,'name')[1].split()[2])
        if original[n-1][1]>=120:continue
        delta=offsets[original[n-1][2]]
        for q in children(one(one(t,'polygon'),'pts'),'xy'):q[2]=r(q[2]+delta)
        counts['zones']+=1
        change(old,t)
    assert counts=={'edges':56,'zones':28} and len(moves)==24 and len(tracks)==15,(counts,tracks)
    return src,dict(moves=moves,tracks=dict(tracks),objects=dict(counts),rows=rows)


def run(cli,folder):
    path=folder/'board/return/PowerControl_B.kicad_pcb'
    assert sha(path)==BASE
    _,doc=inspect()
    with tempfile.TemporaryDirectory(prefix='.film-fit-',dir=L)as tmp:
        stage=Path(tmp)
        for name,h in doc['candidate'].items():
            q=stage/name
            q.parent.mkdir(parents=True,exist_ok=True)
            if name==str(PCB):
                src,stats=update(path.read_text(),ROWS)
                q.write_text(src)
                print('pitch.py',stats['tracks'],flush=True)
            else:
                q.write_bytes((ret.ROOT/name).read_bytes())
                assert sha(q)==h
        pcb=stage/PCB
        before=sha(pcb)
        report=trial.refill(cli,pcb)
        issues=sum((report[n]for n in ('violations','unconnected_items','schematic_parity')),[])
        print('pitch.py',before,sha(pcb),'issues',len(issues),flush=True)
        for v in issues[:25]:print(v['type'],v['description'],[i['description'] for i in v['items']])
        assert not issues
        save=folder/'board/ladder'
        save.mkdir(parents=True,exist_ok=True)
        f=save/path.name
        f.write_bytes(pcb.read_bytes())
        data=dict(**stats,prior=BASE,pcb_hash=sha(f),before=before,code=sha(Path(__file__)),**HOLD)
        (E/'pitch.json').write_text(json.dumps(data,sort_keys=True,indent=1)+'\n')


if __name__=='__main__':
    assert __debug__
    run(sys.argv[1],Path(sys.argv[2]))
