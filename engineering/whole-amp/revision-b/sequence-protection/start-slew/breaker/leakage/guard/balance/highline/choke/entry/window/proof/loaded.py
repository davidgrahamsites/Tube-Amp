"""Recheck the 14 s run with two voltage dividers and the test port disconnected."""
from contextlib import contextmanager
from unittest.mock import patch
import json,sys
from test_port import active as a, E

SPEC=a.ALL['fixed']
def path(i):
    return E/f'loaded-{i:02d}.json'

def sense(deck):
    # Two independent 601k readouts at low tolerance. The disconnected port
    # adds up to 100 uA at 600 V. Use 2 nF across the complete network.
    assert deck.count('\n.end\n')==1
    text="""Rproof_A charge main 598896.5
Rproof_B charge main 598896.5
Rproof_off charge main 6meg
Cproof_total charge main 2n
"""
    return deck.replace('\n.end\n','\n'+text+'.end\n')

@contextmanager
def loaded():
    original=a.e.entry
    def wrap(*args,**kw):
        return sense(original(*args,**kw))
    with patch.object(a.e,'entry',wrap):
        yield

def check(i,row):
    with loaded():
        margin=a.check_hash('fixed',i,row)
    return margin,[v['always'] for v in a.vote(row)]

def generate(i,attempt):
    spec=SPEC[i][1]
    with loaded(),a.revise('fixed',spec[0]) as readings:
        row=a.e.record(spec,method=11+attempt,closure=1.106)
    row['sampler']=readings
    margin,v=check(i,row)
    return row,margin,v

if __name__=='__main__':
    assert __debug__
    i=int(sys.argv[1])
    attempt=int(sys.argv[2])
    row,m,v=generate(i,attempt)
    out=json.dumps(row,indent=1,allow_nan=False)+'\n'
    if sys.argv[3:]==['--save']:
        path(i).write_text(out)
    assert path(i).read_text()==out
    print(i,attempt,m,row['result']['max_A'],v,flush=True)
