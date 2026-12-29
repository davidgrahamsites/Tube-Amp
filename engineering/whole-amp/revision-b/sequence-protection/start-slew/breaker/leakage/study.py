from solve import one
from feed import E
import json,sys

def point(**kw):return dict(dict(v=0.,delay=10,open='A'),**kw)
def pilot():
    for v in (0.,267.):
        for extra in [dict(old=True),{},dict(offset=12),dict(offset=12,delay=60),dict(third=True),
                      dict(offset=12,third=True),dict(offset=12,collapse=True),dict(offset=12,jam=1)]:
            yield 'pilot',point(v=v,**extra)
def run(gen,name):
    rows=[]
    for i,(group,p) in enumerate(gen()):
        r=one(p)
        rows.append(dict(i=i,group=group,**r))
        print(i,group,*[round(r[k],5)if r[k] is not None else '-' for k in ['feed_us','worst_uA','feed_tail_uA','lowest_V','peak_V']],flush=True)
    dest=E/(name+'.json')
    if sys.argv[-1]=='--save':dest.write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
    assert rows==json.loads(dest.read_text())
if __name__=='__main__':run(pilot,'pilot')
