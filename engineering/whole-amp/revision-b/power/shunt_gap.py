"""Recreate the archived supply and timing with only five saved voltages."""
from pathlib import Path
from unittest.mock import patch
import sys
import separation
from shunt_window import SPACING,read,sha
from double_burst import case

PROBES=('htct','heater','envelope','b_screen','fallback_ma')


def trimmed(*args):
    deck,nodes,info=case(*args)
    assert set(PROBES)<=set(nodes)
    return deck,PROBES,info


def save(folder,line,ms,steps):
    fixture,=[c for c in read(SPACING)['runs']if (c['line_V'],c['period_ms'],c['steps'])==(line,ms,steps)]
    assert ms>=800 and not read(SPACING)['release']
    target=folder/f'gap-{line}-{ms}-{steps}.json'
    if not (target.is_file()and target.with_suffix('.npz').is_file()):
        with patch.object(separation,'case',trimmed):separation.solve(folder,line,ms,steps)
    data=read(target)
    assert data['fixture']==fixture['fixture']
    assert data['envelope_source']==sha(Path(separation.__file__))
    assert data['onset_s']==[.3,.3+ms/1000] and data['line_V']==line and data['steps']==steps
    print('shunt_gap.py',line,ms,steps,data['samples'],flush=True)


if __name__=='__main__':
    for k in sys.argv[2:]:save(Path(sys.argv[1]),*map(int,k.split(':')))
