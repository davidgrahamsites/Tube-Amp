"""Acquire the warm 198 V output at one fixed pickup level. No physical connections."""
from pathlib import Path
import sys
import json
import time
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'power'))
import rating_source as src

SENSORS=('pickup','speaker','el34_ga','k_a','el34_gb','k_b','pi_p1','pi_p2','b_main')
def capture(deck,step,end):
    t0=time.monotonic()
    print('capture.py | 198 V,',step,'steps per cycle, stop',end,'s',flush=True)
    t,w=src.p.rated.run_transient(deck,SENSORS,end,step,min(end,.201))
    print('Time used',round(time.monotonic()-t0,2),'s. Samples',len(t),'last',t[-1],flush=True)
    return t,w

def record(folder,original,channel,level,step,end):
    from rated_signal import reduced
    d=src.p.parallel.hot.hot.driven_deck(reduced(original,channel),level)
    fp=src.p.fixture_hash(d)
    file=folder/f'{channel}-{level:g}-{step}-{end:g}-{fp[:10]}.npz'
    if not file.exists():
        t,w=capture(d,step,end)
        assert np.all(np.diff(t)>0) and all(np.isfinite(x).all() for x in w.values())
        np.savez(file,t=t,**w,fixture=fp)
    with np.load(file) as raw:
        wave={k:raw[k] for k in raw.files}
    return wave

def probe(wave,end):
    grid=end+(np.arange(2560)/256-10)*.001
    out=np.interp(grid,wave['t'],wave['speaker'])
    v=np.abs(np.fft.rfft(out)[10*np.arange(1,11)])*2/len(out)
    return (float(v[0]**2/16),float(100*np.linalg.norm(v[1:])/v[0]))


def verified_deck(folder):
    """Bind a newly exported warm schematic to the archived model signature."""
    import rebuild_warm
    from rated_signal import RECORD,RATED
    if not any(folder.iterdir()):
        rebuild_warm.generate(folder,Path.home()/'.cache'/'renegade')
    d,_=src.model_at(folder,198)
    src.check_base(d)
    deck=src.driven(d,RATED,RECORD['initial_slow_nodes_V'])
    assert src.p.fixture_hash(deck)==RECORD['applied_deck_sha256']
    return deck
