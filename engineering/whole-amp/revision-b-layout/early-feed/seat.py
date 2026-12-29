"""Move the H4 bore and both ground exclusions together. Keep the In3 and In5 changes."""
from contextlib import contextmanager
from unittest.mock import patch
from pathlib import Path
import sys
import center
from center import p,m
from bend import disk,base
HOLE=(3.70,72.20)


def factory():
    return {**center.factory(),Path(__file__).name:p.sha(Path(__file__))}


@contextmanager
def drawing():
    assert base.HOLE==disk.SITES_FIXED['H4'][:2]
    with (center.drawing(),patch.object(base,'HOLE',HOLE),
          patch.dict(disk.SITES_FIXED,{'H4':(*HOLE,0.,3.76)}),
          patch.object(m,'dependencies',factory)):
        yield


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1]).resolve()
    with drawing():
        m.build(root)
    print('seat.py',HOLE,center.RUNS[4])
