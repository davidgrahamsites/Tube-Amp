"""Place the In5 diagonal midway between the constraints at C12 and R551."""
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
import sys
import bend
from bend import p,m
RUNS=list(bend.RUNS)
net,layer,width,nodes=RUNS[4]
assert (net,layer,width)==('HREF','In5.Cu',.8) and nodes[3:5]==[(37.50,67.45),(40.1,64.85)]
RUNS[4]=(net,layer,width,nodes[:3]+[(37.5,67.68),(40.1,65.08)]+nodes[5:])
FULL=RUNS+bend.FULL[len(RUNS):]


def factory():
    return {**bend.factory(),Path(__file__).name:p.sha(Path(__file__))}


@contextmanager
def drawing():
    with (patch.multiple(bend,RUNS=RUNS,FULL=FULL),bend.drawing(),patch.object(m,'dependencies',factory)):
        yield


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1]).resolve()
    with drawing():
        m.build(root)
    print('center.py',RUNS[4])
