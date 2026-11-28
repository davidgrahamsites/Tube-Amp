"""CB-078. Replace both fixed PLAY bias sources with finite, floating storage networks."""
from itertools import product
import json
import multiprocessing
import re
import sys
from unittest.mock import patch

import numpy as np

from centered_gain import PAIR, PARTS
from centered_tones import tone
from output_thermal_budget import read, RESULTS
from receiver_tolerances import gain


def bank(deck, suffix, feed, damping):
    pattern = rf"(?m)^Vhold18{suffix} (\S+) (\S+) (\S+)$"
    def substitute(match):
        top, ref, voltage = match.groups()
        def node(name):
            return f"{name}78{suffix}"
        return f"""Vhold18{suffix} {top} {node('port')} 0
Vfeed78{suffix} {node('source')} {ref} {voltage}
Rfeed78{suffix} {node('source')} {node('port')} {feed}
Lneck78{suffix} {node('port')} {node('bank')} .25n
Lbulk78{suffix} {node('bank')} {node('coil')} 15n
Rbulk78{suffix} {node('coil')} {node('can')} {.018+damping}
Cbulk78{suffix} {node('can')} {ref} 2640u
Lcer78{suffix} {node('bank')} {node('lead')} .25n
Rcer78{suffix} {node('lead')} {node('ceramic')} {.00375+damping}
Ccer78{suffix} {node('ceramic')} {ref} 8u
Rleak78{suffix} {node('can')} {ref} 5455
Eprobe78{suffix} {node('probe')} 0 {top} {ref} 1"""
    deck, count = re.subn(pattern, substitute, deck)
    assert count == 1
    return deck


def playing(job):
    sic, diode, base, feed, damping, voltage = job
    load = gain._load
    command = gain.pulse_winding._cmd
    telemetry = {}
    def insert(deck):
        for suffix in ('', 'B20'):
            deck = bank(deck, suffix, feed, damping)
        load(deck)
    def capture(cmd):
        if cmd.startswith('save '):
            cmd += ' v(probe78) v(probe78b20)'
        if cmd == 'destroy all':
            times = np.asarray(gain.sp.vector('time'))
            if len(times) and times[-1] >= .006 * (1-1e-8):
                sample = times >= times[-1] - .0005
                for label, vector in [('A','v(probe78)'),('B','v(probe78b20)')]:
                    volts = np.asarray(gain.sp.vector(vector))[sample]
                    telemetry[label] = [float(min(volts)), float(max(volts))]
        command(cmd)
    hot = base['corner']
    sign = base['cap_corner_sign']
    spec = (sic,diode,'audio',None,base['terminal_pF'],4559,
            ('tone',base['value'],hot,voltage,voltage,None,0,False))
    args = ((tuple(base['charger_pair_pF']),spec),PAIR,PARTS,sign,base['RISO_ohm'])
    with patch.object(gain,'_load',insert), patch.object(gain.pulse_winding,'_cmd',capture):
        result = tone((args,base['harness_pF'],base['contact_pF']))
    if result['completed']:
        assert set(telemetry) == {'A','B'}
    return dict(result,feed_ohm=feed,damping_ohm=damping,source_V=voltage,
                bank_envelopes_V=telemetry,fixed_gain_dB=base['gain_dB'],fixed_thd_pct=base['thd_pct'])


if __name__ == '__main__':
    sic, diode = sys.argv[1:3]
    fixed = read('centered-tones')['rows']
    witnesses = [max(fixed,key=lambda r:r['gain_dB']),min(fixed,key=lambda r:r['gain_dB']),
                 max(fixed,key=lambda r:r['thd_pct'])]
    jobs = ((sic,diode,row,feed,damper,voltage) for row,feed,damper,voltage in
            product(witnesses,(.5,10),(.18,.22),(2.04,2.16)))
    with multiprocessing.get_context('spawn').Pool(3,maxtasksperchild=2) as pool:
        rows = pool.map(playing,jobs,chunksize=1)
    (RESULTS/'playing-banks.json').write_text(json.dumps(dict(rows=rows),indent=1,default=float)+'\n')
