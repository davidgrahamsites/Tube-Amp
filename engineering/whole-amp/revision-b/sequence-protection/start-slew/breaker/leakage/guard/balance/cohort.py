"""Reference replays, adverse parameters, loss of excitation and adjacent operating points."""
from pilot import OLD,E,attempt,ok
import sys,json
C=OLD[208][2]
def cases(name):
    if name=='full':yield from OLD
    if name=='timing':
        for corner,values in [('weak',dict(rs=95,ron=2,cp=300,trip=.032)),('strong',dict(rs=105,ron=.3,cp=80,trip=.022,hot=True))]:
            for phase in range(40):
                yield phase,corner,dict(C,phase=phase,**values)
    if name=='margin':
        for bias in (19.75,19.80,19.85,19.90,20,20.10):
            for phase in (0,10,20,30):
                yield phase,'overlap',dict(C,phase=phase,prior=bias,rs=95,trip=.032)
        for phase in (0,11,21,27):
            for ns in (50,25,10):
                yield phase,'fine',dict(C,step=ns,phase=phase)
        for i in [87,101,208]:
            for phase in (10,20,30):
                yield i,'switching',dict(OLD[i][2],phase=phase)
        for m in ('low','high'):
            for delay in (None,20,60):
                yield 208,m,dict(C,switch=m,delay=delay)
def run(name,lane,n):
    path=E/f'{name}-{lane}.json'
    rows=[]
    for j,(i,g,p) in enumerate(cases(name)):
        if j%n!=lane:continue
        try:r=attempt(p)
        except Exception as exc:
            print('ABORT',j,str(exc)[:230],flush=True);rows.append(None);continue
        rows.append(dict(case=j,id=i,kind=g,**r))
        print(j,g,ok(r),r['feed_us'],r['worst_uA'],len(r['errors']),flush=True)
    assert all(rows)
    if '--save' in sys.argv:path.write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
    assert json.loads(path.read_text())==rows
if __name__=='__main__':run(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))
