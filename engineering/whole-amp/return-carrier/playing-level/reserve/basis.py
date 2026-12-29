"""Reuse the frozen board, prior AC fit and loaded K circuit."""
import sys,json
from pathlib import Path
D=Path(__file__).resolve().parent
E=D/'evidence'
B=D.parent
R=B/'recovery'
sys.path[:0]=[str(R),str(B)]
import solve_k as recovered
import switching as sw
from switching import np,read,sp,sha,sha256,fixture,calibrate,board,variant,fingerprint,LIMITS,AC,HZ,STOP
CONTROL=(1198.,780.)
CASES=('heavier','lighter')
def deck(data,case,bank):
    trim,v=calibrate(data,case,bank)
    assert abs(v-sw.TARGET)<1e-6
    return trim,variant(fixture(data,case,'held',trim,bank=bank),12500,'active')
def write(stem,doc):
    assert __debug__ and sys.argv[-1] in ('--check','--save')
    p=E/(stem+'.json')
    if sys.argv[-1]=='--save':p.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
    assert read(p)==json.loads(json.dumps(doc,allow_nan=False)),p
