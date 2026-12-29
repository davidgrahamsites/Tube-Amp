"""Replay the independent front end and loss histories at the selected 1.10 s decision."""
from pathlib import Path
from hashlib import sha256
import json,sys
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'evidence'
import timing as t
import front_study as front
import restore_times as off
import restart_study as restart
import early_gate as gate

CLOSE=round(t.EDGE+.006,6)
ALL={'loss':list(off.cases()),'front':list(front.cases())}


def model():
    return restart.clamp.read_model(restart.DEFAULT)


def run(tag,i,variant=0):
    args=ALL[tag][i]
    step=(40e-6,20e-6,10e-6)[variant]
    if tag=='loss':return off.run(args,model(),step,t.EDGE)
    assert tag=='front'
    return front.run(args,step,CLOSE)


def path(tag,i):
    return OUT/f'confirm_{tag}-{i:03d}.json'


def check_hash(tag,i,row):
    args=ALL[tag][i]
    assert tuple(row['case'])==args
    text=off.net(args,model())[0] if tag=='loss' else front.build(args,CLOSE)
    assert row['sha256']==sha256(text.encode()).hexdigest()
    assert row['n']>1000
    assert abs(row['marks'][-1 if tag=='loss' else 1]['time_s']-t.EDGE)<1e-7


if __name__=='__main__':
    assert __debug__
    _,tag,index,attempt,*save=sys.argv
    i=int(index)
    row=run(tag,i,int(attempt))
    check_hash(tag,i,row)
    body=json.dumps(row,indent=1,allow_nan=False)+'\n'
    if save==['--save']:
        path(tag,i).write_text(body)
    assert path(tag,i).read_text()==body
    print(tag,i,attempt,flush=True)
