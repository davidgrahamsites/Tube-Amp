"""Contrast the separate Mable probe readings with two candidate winding ratios."""
from pathlib import Path
from math import pi, log10
import csv
import json

ENG = Path(__file__).resolve().parents[5]
FOLDER = ENG / 'scope-link/evidence/2026-12-27-mable'
LEVELS = FOLDER / 'output-levels/results.csv'
SWEEP = FOLDER / 'input-sweep/paired-levels.csv'
B = ENG / 'whole-amp/revision-b'
OBSERVATIONS = B / 'evidence/loose-observations.js'
REFERENCE = B / 'evidence/loose-fixture.json'


def pair(n, f, cap=2700, low=.6, high=164.2, ohms=49700., leakage=7.799288355, port=1000.):
    """Hold the 50 ohm source fixed while moving the 10 MΩ, 20 pF probe."""
    s = 2j*pi*f
    probe = 1e-7 + s*20e-12
    load = 1/ohms + s*(port+cap)*1e-12
    z = low + s*leakage*1e-6
    def read(input_side):
        y = load if input_side else load+probe/2
        yp = probe if input_side else 0
        a = 1+high*y
        m = 1/(s*.10) + n*n*y/a
        b = 1+z*m
        d = b + 50*(m+yp*b)
        # Start with 1 V at the load and reflect the current. Check both transfers.
        core_v = a/n
        low_i = n*y + core_v/(s*.10)
        low_v = core_v+low_i*z
        source_v = low_v+50*(low_i+yp*low_v)
        assert abs(low_v/source_v-b/d) < 1e-12 and abs(1/source_v-n/a/d) < 1e-12
        return abs(b/d if input_side else n/a/d)
    before, during = read(True), read(False)
    return dict(input_mVpp=200*before, output_Vpp=.2*during, gain=during/before)


def calculate(base, trial):
    observed = json.loads(OBSERVATIONS.read_text().split('=', 1)[1].strip().rstrip(';'))['bench']
    assert observed['parallel_kohm'] == 49.7 and observed['p1_ohm'] == [164.1,164.2]
    assert observed['second_ohm'] == .6 and '272J2000V' in observed['capacitor_mark']
    earlier = json.loads(REFERENCE.read_text())['pair']['apparent_gain']
    control = pair(base,1000,low=.5,high=172.5,ohms=50000,leakage=10,port=0)
    assert abs(control['gain']-earlier) < 1e-11
    with LEVELS.open() as f:
        selected = [row for row in csv.DictReader(f) if row['run']=='wide' and row['mVpp']=='358']
    assert [x['step'] for x in selected] == ['08','16']
    levels = []
    for row in selected:
        gain = 1000*float(row['Vrms'])/float(row['input_mVrms'])
        assert abs(gain - float(row['gain'])) < 1e-10
        levels.append(dict(step=row['step'], timebase_us=int(row['us']), input_mVrms=float(row['input_mVrms']),
                      output_Vrms=float(row['Vrms']), gain=gain,
                      delta_from_base_dB=20*log10(gain/pair(base,1000)['gain'])))
    with SWEEP.open() as f:
        rows = [row for row in csv.DictReader(f) if row['step'] in ('19','26','29','32')]
    assert [float(r['hz']) for r in rows] == [1000,5000,10000,20000]
    records = []
    for row in rows:
        f = int(float(row['hz']))
        observed = dict(input_mVpp=1000*float(row['input_Vpp']), output_Vpp=float(row['output_Vpp']),
                        gain=float(row['gain']))
        records.append(dict(step=row['step'], Hz=f, screen=observed, reference=pair(base,f), trial=pair(trial,f)))
    assert abs(records[0]['trial']['gain']-levels[0]['gain']) < .001
    assert records[-1]['trial']['input_mVpp'] > 1.15*records[-1]['screen']['input_mVpp']
    return dict(probe_change_control=control, levels=levels, source_200mVpp=records,
                assumptions=dict(source_ohm=50, probes_Mohm=10, probe_pF=20, external_kohm=49.7,
                  external_nF=2.7, port_pF=1000, high_ohm=164.2, low_ohm=.6, leakage_uH=7.799288355, core_H=.1))
