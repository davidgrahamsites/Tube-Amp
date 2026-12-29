"""Use existing inner copper at the three original row positions. Do not change the pad-to-edge setback."""
from pitch import *
from film_source import read
BOARD=L/"ground-review"/PCB
def verify():
    d=read(L/"ground-return/evidence/project.json")
    assert all(sha(L/k)==v for k,v in d["factory"].items()) and sha(BOARD)==d["candidate"][str(PCB)]
    return d
from fit_native import Copper

LIMITED={'B_PRE':{87.:1.8,101.8:2.8},'HREF':{87.05:2.}}
WIDTH={'B_PRE':{87.:1.3,101.8:1.8},'HREF':{87.05:1.3}}
def wider(src,options=WIDTH):
    c=Copper(src)
    moves=[]
    for (net,key,a),rules in c.sections.items():
        if (net,key)not in (('HREF','In5.Cu'),('B_PRE','In2.Cu')):continue
        for old,b in rules:
            if min(b[1],a[1])<87 or max(a[0],b[0])>118.8:continue
            width=one(sx.loads(old),'width')[1]
            if a[0]==b[0]:
                if net=='HREF':
                    new=1.6 if b[1]==116.5 else 2.8
                else:new=.8 if a[0]==61.795 else 1.6
            else:
                assert a[1]==b[1]
                new=options[net][a[1]]
            assert new>width
            c.drop(net,key[:-3],(*a,*b))
            c.add(net,key[:-3],new,a,b)
            moves.append(dict(net=net,layer=key,start=a,end=b,old=width,new=new))
    assert len(moves)==17,len(moves)
    return c.finish(),moves


def run_width(cli,folder):
    doc=verify()
    assert sha(BOARD)==BASE
    with tempfile.TemporaryDirectory(prefix='.film-fit-',dir=L)as tmp:
        root=Path(tmp)
        for key,h in doc['candidate'].items():
            f=root/key
            f.parent.mkdir(parents=True,exist_ok=True)
            if key==str(PCB):
                src,stats=wider(BOARD.read_text())
                f.write_text(src)
            else:
                f.write_bytes((BOARD.parents[1]/key).read_bytes())
                assert sha(f)==h
        board=root/PCB
        first=sha(board)
        print('spread_trace.py',len(stats),first,flush=True)
        result=trial.refill(cli,board)
        issues=sum((result[n]for n in ('violations','unconnected_items','schematic_parity')),[])
        print('spread_trace.py',sha(board),len(issues),'issues',flush=True)
        for v in issues[:22]:print(v['type'],v['description'],[(i['description'],i['pos'])for i in v['items']])
        assert not issues
        save=folder/'board/ladder'
        save.mkdir(parents=True,exist_ok=True)
        f=save/board.name
        f.write_bytes(board.read_bytes())
        data=dict(changes=stats,prior=BASE,pcb_hash=sha(f),before=first,code=sha(Path(__file__)),
             basis=sha(HERE/'pitch.py'),**HOLD)
        (E/'width.json').write_text(json.dumps(data,sort_keys=True,indent=1)+'\n')


if __name__=='__main__':
    assert __debug__
    run_width(sys.argv[1],Path(sys.argv[2]))
