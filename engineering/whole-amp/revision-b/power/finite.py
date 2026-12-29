"""Use continuous control resistance for delayed shunts when ideal switch closure cannot converge."""
import json
import sys
from functools import partial
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch

import models as m
import startup


def finite(deck, rise):
    for tag in ('GREF','GREF2'):
        key = f'S{tag} {tag} {tag}_K TRACK 0 REFREADY'
        if key in deck:
            # Timed small-signal shunt contact only. Keep the 10 milliohm on state.
            deck=deck.replace(key,f'B{tag} {tag} {tag}_K I=V({tag},{tag}_K)*(1e-13+100*V(TRACK)^4)')
    if rise is not None:
        delay_line = next(l for l in deck.splitlines() if l.startswith('Vtrack '))
        t=float(delay_line.split()[-4])
        deck=m.replace_card(deck,'Vtrack',f'Vtrack track 0 PWL(0 0 {t} 0 {t+rise} 1)')
    return deck


def test(args, scratch, model):
    i, desc, rise = args
    original=startup.modify
    def shaped(net, job):
        return finite(original(net,job),rise)
    with patch.object(startup,'modify',shaped):
        print('finite control', i, rise,flush=True)
        result=startup.run(desc,model)
    result['reference_conductance_rise_s']=rise or 1e-6
    print('solved',i, result.get('signed_regulator_range_V'),flush=True)
    (scratch/f'finite-{i:02}.json').write_text(json.dumps(result,allow_nan=False))
    return result


if __name__=='__main__':
    path=Path(sys.argv[2])
    indices=[int(v) for v in sys.argv[3:]]
    jobs=[(i,j,10e-6) for i,j in enumerate(startup.cases()) if i in indices]
    with ProcessPoolExecutor(2) as pool:
        list(pool.map(partial(test,model=Path(sys.argv[1]),scratch=path),jobs))
