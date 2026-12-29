"""Check a complete warm output run with the two drive feeds and the selected loop."""
from pathlib import Path
from unittest.mock import patch
import sys
import combined as c
import playing as p
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'signal'))
from drive_feed import rewrite

SOURCE=c.NET
VERSIONS={'C':(270,22,12000,4.7,2200),'F':(270,24,12000,4.7,2200)}
NODES=('grade_half','ot_4','snub','dr_p1','dr_cf','dr_feed','midg','midt')


def trial_input(folder,line):
    d=SOURCE(folder,line)
    head,end=d.rsplit('\n.end\n',1)
    assert not end.strip()
    return rewrite(head+'\n',gain=47,common=470,mid=10)+'\n.end\n'


def drive_capture(t,w,end,frequency):
    z=c.capture(t,w,end,frequency)
    for key in NODES[3:]:
        z['tail'][key]=float(w[key][-1])
    return z


def run(folder,option,lines):
    more=tuple(n for n in NODES if n not in p.LATE+p.rated.NODES)
    assert option in VERSIONS
    with patch.dict(c.OPTIONS,VERSIONS),patch.object(c,'NET',trial_input),patch.object(p,'net',c.amended),\
         patch.object(p,'capture',drive_capture),patch.object(p,'LATE',p.LATE+more):
        for s in lines:
            a=s.split(':')
            v=float(a[0]) if '.' in a[0] else int(a[0])
            c.trial(folder,v,option,*map(float,a[1:]))


if __name__=='__main__':
    run(Path(sys.argv[1]),sys.argv[2],sys.argv[3:])
