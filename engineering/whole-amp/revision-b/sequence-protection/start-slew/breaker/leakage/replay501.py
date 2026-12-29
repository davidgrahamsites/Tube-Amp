"""Take each prior feed challenge, retain its faults, and exercise the new independent cutoff."""
from study import point,run,E
import json,sys

def plan():
    past=json.loads((E.parents[1]/'evidence/qualify.json').read_text())
    assert len(past)==84
    for old in past:
        c=old['params']
        yield 'archived',point(v=c['initial'],delay=c['monitor'],third=True,replay=c,clamp=True,step=c.get('ns',100))
    for i in [1,4,7,10]:
        c=past[i]['params']
        for option in (dict(oc=False),dict(main=125),dict(main=125,dirt=5,source='upstream'),dict(stage=125,main=125),
                       dict(oc=False,step=10 if i==1 else 25,delay=60),dict(jam=1,step=25),dict(oc=False,delay=90)):
            yield 'stress',point(**dict(dict(v=c['initial'],delay=10,third=True,replay=c,clamp=True),**option))
def partition(n):
    return (r for i,r in enumerate(plan()) if i%2==n)
if __name__=='__main__':
    n=int(sys.argv[1])
    run(lambda:partition(n),f'replay-{n}')
