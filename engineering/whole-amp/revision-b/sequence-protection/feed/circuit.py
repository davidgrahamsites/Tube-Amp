"""Change both input-to-reference feeds in a private warm or startup model."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
STORE=HERE/'evidence'
SEQ=HERE.parent
PROGRAM=SEQ/'program'
sys.path.insert(0,str(PROGRAM))
import divider
from divider import FALSE,ph,p,np

COUNT=6
VALUE=33000
NOM=COUNT*VALUE
ALLOW=.09
LOW=int(round(NOM*(1-ALLOW)))
HIGH=int(round(NOM*(1+ALLOW)))
SHORT=int(round((COUNT-1)*VALUE*(1-ALLOW)))
assert (NOM,LOW,HIGH,SHORT)==(198000,180180,215820,150150)
CARDS=('RB1 IN RBMID','RB2 RBMID GREF','RB21 IN RB2MID','RB22 RB2MID GREF2')

def feeds(net,resistances=(NOM,NOM)):
    targets=[]
    for i,head in enumerate(CARDS):
        old=p.rated.one_line(net,head+' ')
        assert float(old.split()[-1])==74850.
        new=f'{head} {resistances[i//2]/2:g}'
        targets.append((old,new))
    out=net
    for existing,trial in targets:out=p.parallel.change(out,existing,trial)
    restored=out
    for existing,trial in targets:restored=p.parallel.change(restored,trial,existing)
    assert restored==net
    return out

def write(name,doc,verify):
    assert all(doc[k]is v for k,v in FALSE.items())
    dst=STORE/name
    if verify or dst.exists():assert ph.read(dst)==doc
    else:
        dst.write_text(json.dumps(doc,indent=1,ensure_ascii=False,allow_nan=False)+'\n')
        assert ph.read(dst)==doc
