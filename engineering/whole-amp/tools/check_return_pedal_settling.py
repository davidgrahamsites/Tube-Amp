"""Measure quiet pedal DC transfer through the actual J4 buffer and bridge input filters."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

import numpy as np

from check_return_bridge_waveform import SIM, sp
from check_return_bridge_mute import circuit as loaded_circuit
from check_return_jack_transfer import MAKE_US, jack_deck
from check_return_playing_matrix import digest, store
from return_pedal_reference import checked_models, fixture_hash

READ_MS = (1, 5, 20, 50, 100, 200, 300, 500, 750, 1000, 1200, 1600, 2000, 2400, 2800, 3200)


def front_end(models, dc):
    # Two ideal controlled voltage sources sense signal in the parent deck.
    # Their input admittance is zero, so disconnecting their output stages does
    # not change the 60 kΩ termination or loading of either active filter.
    lines=jack_deck(models,dc,True).splitlines()
    def block(start, end):
        return lines[lines.index(start):lines.index(end)+1]
    includes=[line for line in lines if line.startswith('.include') and 'OPAx134' in line]
    tlv,=[line for line in lines if line.startswith('.include') and str(Path(models.model).resolve()) in line]
    opts=[line for line in lines if line.lower().startswith(('.options','.temp'))]
    nodeset,=[line for line in lines if line.startswith('.nodeset v(eqmid)')]
    assert len(includes)==1 and 'Bsrcp srcp 0 V=7.5+(5)*v(signal)' in lines and 'Bsrcn srcn 0 V=7.5+(-5)*v(signal)' in lines
    return '\n'.join(['Quiet return command settling',*opts,*includes,
                      *block('VLV pos15 0 15','RLOW2 low invlow 38200'),
                      *block(tlv,'Reqchip signal 0 60k'),nodeset,'.end',''])


def run(args):
    models,dc,step_us=args
    deck=front_end(models,dc)
    sp.load(deck)
    try:
        sp.cmd('option method=gear itl4=300')
        sp.cmd('save v(signal) v(tip) v(eqmid)')
        stop=MAKE_US*1e-6+READ_MS[-1]*1e-3
        sp.cmd(f'tran {step_us}u {stop} 0 {step_us}u')
        t=1e3*np.array(sp.vector('time'))-MAKE_US/1000
        wave=10*np.array(sp.vector('v(signal)'))
        if t[-1]<READ_MS[-1]-1e-6 or not np.isfinite(wave).all():
            raise RuntimeError((dc,step_us,t[-1]))
        initial=float(np.interp(-.6,t,wave))
        tip=float(np.interp(1,t,sp.vector('v(tip)')))
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    # Subtract the actual quiet DC operating point before examining each bound.
    move=wave-initial
    after=t>=0
    rows=[]
    for threshold in (.001,.0001):
        violations=np.flatnonzero(after & (abs(move)>threshold))
        last=int(violations[-1]) if len(violations) else None
        bound = 0.
        if last is not None:
            bound = float(t[last+1]) if last+1<len(t) else None
        rows.append(dict(threshold_V=threshold,within_through_end_from_ms=bound))
    return dict(pedal_DC_mV=dc,step_us=step_us,completed_after_make_ms=float(t[-1]),deck_sha256=fixture_hash(deck),
                quiet_command_V=initial,tip_at_1ms_V=tip,thresholds=rows,
                largest_abs_excursion_V=float(max(abs(move[after]))),samples=[
                    dict(after_make_ms=ms,command_V=float(np.interp(ms,t,wave)),
                         excursion_V=float(np.interp(ms,t,move))) for ms in READ_MS])


def main(paths):
    source=SIM/'return-equalizer-trim.json'
    models=checked_models(json.loads(source.read_text()),*paths)
    jobs=[(models,dc,s) for dc in (0,-10,10) for s in (40,20)]
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(run,jobs))
    checks=[]
    for dc in (0,-10,10):
        pair=[r for r in rows if r['pedal_DC_mV']==dc]
        a,b=pair
        deck=loaded_circuit(models,dc,'hold_bridge_mute')
        sp.load(deck)
        try:
            sp.cmd('option method=gear itl4=300')
            sp.cmd('save v(signal) v(pi_g1)')
            end_us=MAKE_US+1000
            sp.cmd(f'tran .25u {end_us}u 0 .25u')
            t=sp.vector('time')
            if abs(t[-1]-end_us*1e-6)>1e-12:
                raise RuntimeError('Full receiver control did not reach 1 ms after contact')
            full=float(10*sp.vector('v(signal)')[-1])
            phase_splitter=float(sp.vector('v(pi_g1)')[0])
        finally:
            sp.cmd('destroy all')
            sp.cmd('remcirc')
        err=abs(b['samples'][0]['command_V']-full)
        dif=max(abs(x['command_V']-y['command_V']) for x,y in zip(a['samples'],b['samples'],strict=True))
        bounds=[(x['within_through_end_from_ms'],y['within_through_end_from_ms']) for x,y in zip(a['thresholds'],b['thresholds'],strict=True)]
        duration=max(abs(x-y) for x,y in bounds) if all(None not in p for p in bounds) else None
        checks.append(dict(pedal_DC_mV=dc,at_1ms_complete_circuit_V=full,control_difference_V=err,
                           full_parent_deck_sha256=fixture_hash(deck),full_precontact_PI_grid_V=phase_splitter,
                           sampled_step_delta_V=dif,last_crossing_step_delta_ms=duration,
                           verified=err<.0001 and dif<.0001 and duration is not None and duration<.1))
    owners=[Path(__file__),Path(__file__).with_name('check_return_jack_transfer.py'),Path(__file__).with_name('check_return_bridge_mute.py'),source,*paths]
    store(SIM/'return-pedal-settling.json',dict(checkpoint='CB-421',hardware_verified=False,
          source_sha256={p.name:digest(p) for p in owners},cases=rows,checks=checks,
          scope='Screens the upstream differential bridge command only; 1 mV and 0.1 mV are excursion levels for timing comparison. '
                'Neither level is a speaker acceptance threshold. Actual pin-12 timing, driven load, and restart pulse are outside this fixture.'))


if __name__=='__main__':
    main(list(map(Path,sys.argv[1:])))
