"""Retain solver exceptions separately. Never select by electrical outcome."""
import json,sys
from study import one,E
from replay501 import partition
from final501 import lane

def options(p):
    yield p
    for mode in ('hot','direct','preset'):
        yield dict(p,solver=mode)
    for step in (50,10,75):
        for mode in ('hot','preset'):
            yield dict(p,step=step,solver=mode)

def verify(name,i,group,p):
    trials=[]
    for q in options(p):
        try:
            record=one(q)
            assert record['gate_max']<13 and record['lowest_V']>-2
        except (AssertionError,IndexError,ValueError) as ex:
            trials.append(str(ex).split(' {')[0][:110])
            continue
        return dict(i=i,group=group,attempts=len(trials)+1,rejected=trials,**record)
    raise ValueError((name,i,p,trials))

def record(name,n):
    cases=(partition(n) if name=='replay' else lane(n))
    rows=[]
    dest=E/f'{name}-{n}.json'
    for i,(g,p) in enumerate(cases):
        row=verify(name,i,g,p)
        print(i,g,row['attempts'],row['feed_us'],row['worst_uA'],flush=True)
        rows.append(row)
    if sys.argv[-1]=='--save':dest.write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
    assert rows==json.loads(dest.read_text())
if __name__=='__main__':record(sys.argv[1],int(sys.argv[2]))
