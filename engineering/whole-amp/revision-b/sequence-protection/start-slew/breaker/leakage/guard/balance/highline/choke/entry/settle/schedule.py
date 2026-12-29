"""Run exactly one delayed lead check in an isolated ngspice process."""
from pathlib import Path
from hashlib import sha256
import json,sys
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'evidence'
sys.path.insert(0,str(ROOT.parent))
import entry_trial as ent
import front_study as front
import restore_times as off
import check_contacts as contacts
import restart_study as restart
import early_gate as gate

CLOSE=.806
PERMIT=.800
ALL={'loss':list(off.cases()),'front':list(front.cases()),'contacts':list(contacts.cases()),
     'start':list(restart.cases()),'full':list(ent.test.models())}

def model():
    return restart.clamp.read_model(restart.DEFAULT)


def run(tag,i,variant=0):
    args=ALL[tag][i]
    step=(40e-6,20e-6,10e-6)[variant]
    if tag=='loss':return off.run(args,model(),step,PERMIT)
    if tag=='front':return front.run(args,step,CLOSE)
    if tag=='start':return restart.run(args,model(),closure=CLOSE,step=step)
    if tag=='contacts':
        assert variant==0
        return contacts.run(args,CLOSE)
    assert tag=='full'
    return ent.record(args[1],11+variant,CLOSE)


def path(tag,i):
    return OUT/f'{tag}-{i:03d}.json'

def check_hash(tag,i,row):
    args=ALL[tag][i]
    if tag=='full':
        return ent.verify(row,args[1],CLOSE)
    assert tuple(row['case'])==args
    if tag=='loss':text=off.net(args,model())[0]
    if tag=='front':text=front.build(args,CLOSE)
    if tag=='contacts':text=contacts.make(*args,closure=CLOSE)
    if tag=='start':text=restart.build(args,model(),closure=CLOSE)[0]
    assert row['sha256']==sha256(text.encode()).hexdigest()
    assert row['n']>1000
    if tag in ('loss','front','start'):
        assert row['marks'][-1 if tag=='loss' else 1]['time_s']==PERMIT
    return None


if __name__=='__main__':
    assert __debug__
    _,tag,index,attempt,*save=sys.argv
    i=int(index)
    row=run(tag,i,int(attempt))
    result=check_hash(tag,i,row)
    body=json.dumps(row,indent=1,allow_nan=False)+'\n'
    if save==['--save']:
        path(tag,i).write_text(body)
    assert path(tag,i).read_text()==body
    print(tag,i,attempt,result,flush=True)
