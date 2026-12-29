"""Compare the Carvin Vintage 16 spring send with the Renegade 600R-1 send."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import numpy as np

import spice_runtime as sp

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / 'reverb-600/simulation/transient-rail15-hz1000.cir'
TUBE = ROOT / 'simulation/models/dm12ax7s.inc'
TANK = ROOT / 'reverb-600/simulation/results.json'
FREQUENCIES = (100, 1000, 5000)


def trial(job):
    mode, hz, steps, source_peak = job
    deck = NATIVE.read_text().replace('SIN(0 20 1000)', f'SIN(0 {source_peak} {hz})')
    if mode == 'Carvin':
        start, end = deck.index('C601 fx'), deck.index('RTANK tankin')
        deck = deck[:start] + f'''.include "{TUBE}"
Vhigh supply 0 325
C12 fx filter 82p
R9 filter grid 470k
R10 grid 0 2.2meg
Xv2b plate grid cathode 12AX7A
R12 supply plate 47k
R11 cathode 0 220
C13 cathode 0 470u
C14 plate tankin 47n
R13 tankin 0 1meg
''' + deck[end:]
    assert 'RTANK tankin ti 76.0' in deck and 'LTANK ti 0 0.09472380238689147' in deck
    sp.load(deck)
    sp.cmd('save i(ltank) v(fx) v(tankin)' + (' v(plate) v(cathode) i(vhigh)' if mode == 'Carvin' else ''))
    sp.cmd('op')
    dc = None if mode != 'Carvin' else dict(plate_V=sp.vector('v(plate)')[0],
                    cathode_V=sp.vector('v(cathode)')[0], supply_mA=-1000*sp.vector('i(vhigh)')[0])
    # Start in biased equilibrium. Save the final 12 periods and check slow cathode-bypass settling.
    stop = .4 if mode == 'Carvin' else .16
    dt = 1/(steps*hz)
    sp.cmd(f'tran {dt:.13g} {stop} {stop-12/hz:.13g} {dt:.13g}')
    t = np.asarray(sp.vector('time'))
    assert abs(t[-1]-stop) < 1e-8
    i = np.asarray(sp.vector('i(ltank)'))
    def analyze(end):
        n = 1024
        sample = np.interp(end - (1 - np.arange(n)/n)/hz, t, i)
        rms = 1000 * np.sqrt(np.mean(sample**2))
        ac = np.abs(2 * np.fft.rfft(sample)/n)
        return dict(current_mArms=rms, fundamental_mArms=1000*ac[1]/np.sqrt(2),
                    current_THD_2_to_10_pct=100*np.linalg.norm(ac[2:11])/ac[1])
    row = analyze(stop)
    earlier = analyze(stop - 9/hz)
    assert abs(row['current_mArms']-earlier['current_mArms']) < .003, (job,row,earlier)
    row.update(driver=mode,frequency_Hz=hz,steps_per_cycle=steps,source_peak_V=source_peak,settle_s=stop,
               earlier_current_mArms=earlier['current_mArms'],input_fx_Vpk=float(max(abs(np.asarray(sp.vector('v(fx)'))))),
               anode_operating_point=dc,deck_sha256=sha256(deck.encode()).hexdigest())
    sp.cmd('destroy all')
    sp.cmd('remcirc')
    print(mode,hz,steps,row['current_mArms'],flush=True)
    return row


def main():
    jobs = list(product(('600R-1','Carvin'), FREQUENCIES, (96,192), (20,)))
    jobs.extend(product(('600R-1','Carvin'), (1000,), (96,192), (2,)))
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(trial,jobs))
    for a,b in zip(rows[::2],rows[1::2]):
        assert a['deck_sha256'] == b['deck_sha256'] and abs(a['current_mArms']-b['current_mArms']) < .01
    output=dict(checkpoint='CB-393',hardware_verified=False,source='https://www.diyaudio.com/community/attachments/vintage-16-pdf.524403/',
                drawing='Carvin 30-77101 rev C; V2.B send only',
                source_sha256={str(p.relative_to(ROOT)):sha256(p.read_bytes()).hexdigest() for p in (NATIVE,TUBE,TANK)},
                scope='Shared 20 V peak source and 2 V peak midband control with 100 kohm impedance and 600R-1 passive dry load. '
                      'The Carvin send substitutes for the native send, using ideal 325 V B+ and the same tank ground reference. '
                      '76 ohm measured DC and 94.724 mH inferred from 600 ohm at assumed 1 kHz. The physical tank, '
                      'acoustic return, Carvin original tank and actual B+ supply are outside this trial.',rows=rows)
    (ROOT/'simulation/spring-tube-send.json').write_text(json.dumps(output,allow_nan=False,indent=2)+'\n')


if __name__ == '__main__':
    main()
