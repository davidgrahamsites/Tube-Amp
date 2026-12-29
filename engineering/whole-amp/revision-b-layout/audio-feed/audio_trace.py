"""Test more +15 V copper on In2 without moving the layer transition, Q201 or J1102."""
from pathlib import Path
import sys,tempfile,math,json
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
sys.path.insert(0,str(L/'direct-return'))
import direct_issue as base
from direct_issue import sha,read,PCB,trial,Copper,HOLD
PRIOR=base.OUT/PCB
NEXT=L/'audio-review'
W=1.6
START=(331.5,30.875)
END=(299.375,72.875)
PRE=[START,(331.5,37.25),(299.375,69.375),END]
NEW=[START,(331.5,38.1),(299.375,70.225),END]
SIGN=E/'trace.json'
EXTRA='audio'


def proposed(src):
    c=Copper(src)
    net='+15V'
    for a,b in zip(PRE,PRE[1:]):
        c.drop(net,'In2',(*a,*b))
    c.add(net,'In2',W,*NEW)
    assert len(c.removed)==len(c.pending)==3
    assert abs(math.dist(PRE[1],PRE[2])-math.dist(NEW[1],NEW[2]))<1.e-9
    assert abs(sum(math.dist(a,b)-math.dist(d,e)for a,b,d,e in zip(PRE,PRE[1:],NEW,NEW[1:])))<1.e-9
    return c.finish()


def stage(root,doc):
    for k,h in doc['candidate'].items():
        f=root/k
        f.parent.mkdir(parents=True,exist_ok=True)
        src=base.OUT/k
        assert sha(src)==h
        if k==str(PCB):f.write_text(proposed(src.read_text()))
        else:f.write_bytes(src.read_bytes())
    return root/PCB


def test(cli,model,verify):
    source=base.verify()
    with tempfile.TemporaryDirectory(prefix='.film-fit-',dir=L)as folder:
        pcb=stage(Path(folder),source)
        first=sha(pcb)
        result=trial.refill(cli,pcb)
        issues=sum((result[k]for k in ('violations','ignored_checks','unconnected_items','schematic_parity')),[])
        print('audio_trace.py',sha(pcb),len(issues),flush=True)
        for v in issues[:12]:print(v['type'],v['description'],[(i['description'],i['pos'])for i in v['items']])
        assert not issues
        f=model/'board'/EXTRA/pcb.name
        proof=dict(prior=sha(PRIOR),before=first,pcb_hash=sha(pcb),width_mm=W,old_mm=PRE,new_mm=NEW,**HOLD,
            inputs={str(p.relative_to(L)):sha(p)for p in (base.DOC,Path(__file__),Path(base.__file__),
            Path(trial.__file__),L/'power-fit/fit_native.py',L/'series-load/evidence/local-rails.json')})
        body=json.dumps(proof,indent=1,sort_keys=True,allow_nan=False)+'\n'
        if not verify:
            f.parent.mkdir(parents=True,exist_ok=True)
            f.write_bytes(pcb.read_bytes())
            SIGN.write_text(body)
        assert sha(f)==sha(pcb) and SIGN.read_text()==body and base.verify()==source


if __name__=='__main__':
    assert __debug__
    test(sys.argv[1],Path(sys.argv[2]),'--check'in sys.argv)
