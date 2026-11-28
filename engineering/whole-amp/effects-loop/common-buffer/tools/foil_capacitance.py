"""CB-079. Put the manufacturer's per-body capacitance into both physical feedback dividers."""
from itertools import product
import json
import multiprocessing
import re
import sys
from unittest.mock import patch

from centered_gain import job, band
from foil_divider_stress import PART_LIST
from output_thermal_budget import read, RESULTS
from receiver_tolerances import gain


def bodies(deck, pf):
    def split(match):
        scale = float(match[1]) / 38200
        return f'RLOW2a low lowfbmid {18200*scale}\nRLOW2b lowfbmid invlow {20000*scale}'
    deck, count = re.subn(r'(?m)^RLOW2 low invlow (\S+)$', split, deck)
    assert count == 1
    cards = []
    for value, (name, a, b, _) in zip(pf, PART_LIST):
        assert re.search(rf'(?im)^{name} {a} {b} \S+$', deck), name
        if value:
            cards.append(f'Cbody79{name} {a} {b} {value}p')
    return deck.rsplit('.end', 1)[0] + '\n'.join(cards) + '\n.end\n'


def check(args):
    models, label, row, pf = args
    work = job(models,row['harness_pF'],row['contact_pF'],row['temp_C']==85,
               row['L'],row['C'],row['divider'],row['RISO_ohm'],row['isolation_pF'])
    load = gain._load
    with patch.object(gain, '_load', lambda net: load(bodies(net,pf))):
        result = band(work)
    return dict(result, reference=label, body_pF=pf)


if __name__ == '__main__':
    source = read('centered-gain')
    groups = [('peak',max(source['peak'],key=lambda r:r['high_dB'])),
              ('low',min(source['corners'],key=lambda r:r['low_dB']))]
    jobs = [(sys.argv[1:3],label,row,pf) for (label,row),pf in product(groups,product((0,1),repeat=6))]
    with multiprocessing.get_context('spawn').Pool(3,maxtasksperchild=16) as pool:
        rows = pool.map(check,jobs,chunksize=2)
    (RESULTS/'foil-capacitance.json').write_text(json.dumps(dict(elements=[p[0] for p in PART_LIST],rows=rows),
                                                           separators=(',',':'))+'\n')
