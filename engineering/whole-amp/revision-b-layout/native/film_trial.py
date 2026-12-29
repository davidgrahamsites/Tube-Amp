"""Increase the air gap at C141 on a temporary board with split R21 and R22 loads."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import anode
from anode import SHEET,NEW,PART,PADS,check,sheet

FILM_Y=41.9


def board(main):
    b=anode.board(main)
    edits=[('(at 242.95 43.7 180)','(at 242.95 41.9 180)'),
           ('(start 220.5 43.65)','(start 220.5 41.85)'),
           ('(start 243 43.65)','(start 243 41.85)'),
           ('(end 244.35 43.65)','(end 243 42.3)'),
           ('(start 244.35 43.65)','(start 243 42.3)')]
    for old,new in edits:
        assert b.count(old)==1,old
        b=b.replace(old,new)
    assert '(end 248.25 47.55)'in b
    return b


def run(folder):
    with TemporaryDirectory(dir=folder) as temp,patch.object(check,'design',sys.modules[__name__]):
        root=Path(temp)
        v=check.check(root)
        for m in (anode,anode.cathode):
            f=Path(m.__file__)
            v['inputs'][f.name]=check.sha(f)
        v.update(cathode_y_mm=list(anode.cathode.PADS),film_y_mm=FILM_Y)
        b=folder/'main-film.kicad_pcb'
        (root/check.MAIN.name).replace(b)
        (root/SHEET).replace(b.with_suffix('.kicad_sch'))
        check.dump(b.with_suffix('.json'),v)
        print('film_trial.py',v['pcb'],v['native'],flush=True)


if __name__=='__main__':run(Path(sys.argv[1]).resolve())
