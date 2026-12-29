"""Deliver exactly one selected two-pair change as a reversible diff against B1."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import anode
import film_trial
from split_delivery import verify,E,MAIN,sha,dump,read

NOTICE=E/'drive-pairs-check.json'
CHANGE=E/'drive-pairs.patch'


def package(folder,name):
    module={'both':anode,'film':film_trial}[name]
    verifying='--check' in sys.argv
    recorded=read(NOTICE) if verifying else {}
    if verifying:
        assert name==recorded['name']
        data=recorded['candidate']
    else:
        candidate=folder/f'main-{name}.kicad_pcb'
        data=read(candidate.with_suffix('.json'))
        assert sha(candidate)==data['pcb']
    assert (name=='film')==('film_y_mm'in data)
    for fname,h in data['inputs'].items():
        assert any((p/fname).is_file() and sha(p/fname)==h for p in (E,MAIN.parent,Path(__file__).parent)),fname
    with TemporaryDirectory(dir=folder)as work,patch.object(anode.check,'design',module):
        diff,r=verify(Path(work),data)
    assert r['replayed_pcb']==data['pcb'] and r['replayed_drive']==data['schematic']
    r.update(name=name,wrapper=sha(Path(__file__)),parts=['R21','R22','R145','R146'],
       moving_film=name=='film',each_ohm=200000.,equivalent_ohm=100000.)
    if verifying:
        assert CHANGE.read_bytes()==diff and r==recorded
    else:
        CHANGE.write_bytes(diff)
        dump(NOTICE,r)
    print('paired_delivery.py',name,r['bytes'],r['replayed_pcb'],r['after_replay'],flush=True)


if __name__=='__main__':package(Path(sys.argv[1]).resolve(),sys.argv[2])
