"""Compare bridge output disconnect and receiver gate release during a quiet J4 insertion."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from check_return_bridge_waveform import SIM, change, sp
from check_return_jack_transfer import jack_deck, OPEN_US, MAKE_US, END_US
from check_return_jack_mute import RELEASE_US
from check_return_release_charge import use_terminal_charge
from check_return_playing_matrix import digest, store
from return_pedal_reference import checked_models, fixture_hash

MUTE_US = 100.
MODES = ('enabled', 'hold_bridge_mute', 'release_bridge_mute', 'release_shunts_while_muted')
WINDOWS = (('mute_entry', MUTE_US, OPEN_US), ('gap', OPEN_US, MAKE_US),
           ('make', MAKE_US, RELEASE_US), ('release', RELEASE_US, END_US))
AUDIO = ('fx_return', 'pi_g1', 'speaker')
VOLTAGES = AUDIO + ('out419p','out419n','fp','fn','ex','signal')
CURRENTS = ('lmag','lleak','lfilterp','lfiltern','vclamp419')
STEPS = (.5, .25)


def circuit(models, dc, mode):
    deck = use_terminal_charge(jack_deck(models, dc, True))
    # Preserve the sum of the enabled switch resistance and filter-winding DCR.
    # Disable the two source paths together. Rail diodes can carry winding current
    # in either polarity and each filter capacitor keeps its pre-mute charge.
    ctl = '0'
    if mode != 'enabled':
        edges = f'{MUTE_US}u 0 {MUTE_US+.05}u 3.3'
        if mode == 'release_bridge_mute':
            edges += f' {RELEASE_US}u 3.3 {RELEASE_US+.05}u 0'
        ctl = 'PWL(0 0 '+edges+')'
    setup = [f'Vmute419 mute419 0 {ctl}', 'Vclamp419 vdd419 0 15',
             '.model bridge419 SW(Ron=.09 Roff=1e9 Vt=-1.65 Vh=.1)',
             '.model rail419 D(Is=1e-12 N=1 Rs=.1)']
    for leg in ('p','n'):
        out = 'out419'+leg
        lines = [f'S419{leg} src{leg} {out} 0 mute419 bridge419',
                 f'Rwire419{leg} {out} leg{leg} .0695',
                 f'Dhigh419{leg} {out} vdd419 rail419', f'Dlow419{leg} 0 {out} rail419']
        deck = change(deck, f'Rbridge{leg} src{leg} leg{leg} 0.1595',
                      '\n'.join(lines + (setup if leg == 'p' else [])))
    if mode == 'release_shunts_while_muted':
        for suffix in ('', 'B20'):
            gate = f'Vctl13{suffix} cmd13{suffix} island13{suffix}'
            deck = change(deck, gate+' -18', gate+f' PWL(0 0 {RELEASE_US}u 0 {RELEASE_US+.05}u -18)')
    return deck


def observe(models, dc, mode, step):
    deck = circuit(models, dc, mode)
    sp.load(deck)
    try:
        sp.cmd('option itl4=300 method=gear')
        sp.cmd('save '+' '.join([f'v({n})' for n in VOLTAGES]+[f'i({n})' for n in CURRENTS]))
        sp.cmd(f'tran {step}u {END_US}u 0 {step}u')
        t = np.asarray(sp.vector('time'))*1e6
        row = dict(mode=mode, pedal_DC_mV=dc, step_us=step, deck_sha256=fixture_hash(deck),
                   completed_us=float(t[-1]))
        if t[-1] < END_US - .00001:
            return dict(**row, solver_tail=sp.logs[-5:])
        v = {n:np.array(sp.vector(f'v({n})')) for n in VOLTAGES}
        i = {n:np.array(sp.vector(f'i({n})')) for n in CURRENTS}
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    if not all(np.isfinite(y).all() for y in (*v.values(), *i.values())):
        raise ValueError('Nonfinite transient')
    before = {n:float(np.interp(MUTE_US-1,t,y)) for n,y in v.items()}
    # Stored energies are for the measured differential voltage/current, with the
    # common-mode energy of the two charged 680 nF capacitors reported separately.
    vdiff = v['fp']-v['fn']
    state = {'winding_differential_V':vdiff, 'filter_differential_J':.68e-6*vdiff**2/4,
             'filter_common_mode_J':.68e-6*((v['fp']+v['fn'])/2)**2,
             'magnetizing_J':.5*.2104*i['lmag']**2, 'leakage_J':.5*10e-6*i['lleak']**2,
             'series_filter_J':.5*10e-6*(i['lfilterp']**2+i['lfiltern']**2),
             'supply_clamp_A':i['vclamp419'], 'bridge_command_V':10*v['signal']}
    metrics = {}
    for label,start,stop in WINDOWS:
        select = (t>start) & (t<stop)
        grid = np.r_[start,t[select],stop]
        def sample(y):
            return np.r_[np.interp(start,t,y),y[select],np.interp(stop,t,y)]
        metrics[label] = {}
        for n in AUDIO:
            y = sample(v[n])-before[n]
            metrics[label][n] = dict(min=float(min(y)),max=float(max(y)),
                                     signed_peak=float(y[np.argmax(abs(y))]))
            if n=='speaker':
                metrics[label][n]['energy_into_8ohm_J']=float(np.trapezoid(y*y/8,grid*1e-6))
        metrics[label]['physical_state'] = {n:dict(start=float(np.interp(start,t,y)),
                                                peak_abs=float(max(abs(sample(y))))) for n,y in state.items()}
        metrics[label]['output_pin_range_V'] = [float(min(min(sample(v['out419'+n])) for n in ('p','n'))),
                                               float(max(max(sample(v['out419'+n])) for n in ('p','n')))]
    return dict(**row,before_V=before,windows=metrics)


def main(paths):
    source = SIM/'return-equalizer-trim.json'
    original = SIM/'return-jack-transfer.json'
    ref = json.loads(original.read_text())
    models = checked_models(json.loads(source.read_text()), *paths)
    rows=[]
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs=[pool.submit(observe,models,dc,mode,step) for mode in MODES for dc in (0,-10,10) for step in STEPS]
        for job in as_completed(jobs):
            r=job.result()
            rows.append(r)
            print(r['mode'], r['pedal_DC_mV'], r['step_us'], r['completed_us'],
                  r.get('windows',{}).get('release',{}).get('speaker',{}).get('signed_peak'),flush=True)
    checks=[]
    for mode in MODES:
        for dc in (0,-10,10):
            pair=sorted((r for r in rows if r['mode']==mode and r['pedal_DC_mV']==dc),key=lambda r:r['step_us'])
            check=dict(mode=mode,pedal_DC_mV=dc,paired=False)
            if all('windows' in r for r in pair):
                a,b=(r['windows'] for r in pair)
                dif=max(abs(a[w][n][side]-b[w][n][side]) for w in a for n in AUDIO for side in ('min','max'))
                check.update(paired=True,extrema_delta_V=dif,within_1mV=dif<.001)
                if mode=='enabled':
                    old=next(r['nodes'] for r in ref['cases'] if r['pedal_DC_mV']==dc and r['transfer'] and r['step_us']==.5)
                    # Recombine the split after-make interval before comparing the older control.
                    err=max(abs(f(a['make'][n][side],a['release'][n][side])-old[n]['after_make'][side+'_V'])
                            for side,f in [('min',min),('max',max)] for n in AUDIO)
                    check['CB416_after_make_extrema_delta_V']=err
            checks.append(check)
    owners=[Path(__file__),source,original,*paths]+[Path(__file__).with_name(f+'.py') for f in (
        'check_return_release_charge','check_return_jack_transfer','check_return_equalizer_trim',
        'return_pedal_reference','check_return_jack_mute','check_1608a_return_drive')]
    store(SIM/'return-bridge-mute.json',dict(checkpoint='CB-419',hardware_verified=False,
          datasheet='https://www.ti.com/lit/ds/symlink/tpa3128d2.pdf',source_sha256={p.name:digest(p) for p in owners},
          mute_assert_us=MUTE_US,jack_open_us=OPEN_US,plug_make_us=MAKE_US,release_us=RELEASE_US,
          simulation_end_us=END_US,output_switch_ohm=[.09,1e9],control_edge_us=.05,checks=checks,
          cases=sorted(rows,key=lambda r:(MODES.index(r['mode']),r['pedal_DC_mV'],r['step_us'])),
          scope='Averaged source. Both legs disconnect at assumed timing, with generic rail clamps and a stiff 15 V rail. Enabled before mute. Shunts stay open except in the isolated gate-release control. No silicon restart model, jack detector, PWM ripple, contact bounce, or physical measurements.'))


if __name__=='__main__':
    main(list(map(Path,sys.argv[1:])))
