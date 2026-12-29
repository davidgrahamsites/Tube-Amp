"""CB-416. Record quiet J4 contact transfer with a powered pedal at three DC offsets."""

from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import gettempdir
from return_pedal_reference import checked_models

import numpy as np

from check_return_bridge_waveform import change, SIM, sp
from check_return_equalizer_trim import assemble
from check_return_playing_matrix import digest, store

OPEN_US = 250.0
MAKE_US = 750.0
END_US = 5000.0
NODES = ('tip','cable','low','fx_return','pi_g1','speaker')


def contact_control(node, instant, before, after):
    return f'V{node} {node} 0 PWL(0 {before} {instant}u {before} {instant+1}u {after})'


def jack_deck(models, dc_mV, switch):
    deck = assemble(models, 91)
    if 'RLOAD SPEAKER 0 8.0' not in deck.splitlines():
        raise ValueError('The speaker energy calculation requires the 8 ohm fixture')
    # The 500 pF cable belongs on the plug side before contact. The receiver
    # retains the 1 MΩ tip pull-down and its input model. Sleeve is at ground.
    deck = change(deck,'Clead tip 0 500p','Ccable416 cable 0 500p')
    deck = change(deck,'VINPUT pedal 0 DC 0 AC 1',f'VINPUT pedal 0 {dc_mV*1e-3:.6f}')
    circuit = [
        'Rpedal pedal cable 1k', 'Rnormal416 normal416 0 100',
        'Snormal416 normal416 tip nctl416 0 jack416',
        'Splug416 cable tip pctl416 0 jack416',
        '.model jack416 SW(Ron=.05 Roff=1e12 Vt=.5 Vh=.05)',
        contact_control('nctl416',OPEN_US,1,0 if switch else 1),
        contact_control('pctl416',MAKE_US,0,1 if switch else 0),
    ]
    deck = change(deck,'Rpedal pedal tip 100','\n'.join(circuit))
    for leg, sign in (('p',5),('n',-5)):
        deck = change(deck,f'Esrc{leg} src{leg} 0 signal 0 {sign}',
                      f'Bsrc{leg} src{leg} 0 V=7.5+({sign})*v(signal)')
    return deck


def case(models, dc_mV, switch, step_us, signature):
    deck = jack_deck(models,dc_mV,switch)
    windows = (('open_gap',OPEN_US,MAKE_US),('after_make',MAKE_US,END_US))
    return observe_transfer(deck,dc_mV,switch,step_us,signature,windows)


def observe_transfer(deck, dc_mV, switch, step_us, signature, windows):
    """Measure each named interval relative to the level before contact motion."""
    deck_hash = sha256(deck.encode()).hexdigest()
    cache = Path(gettempdir())/'renegade-cb416'
    cache.mkdir(exist_ok=True)
    saved = cache/(sha256((deck_hash+str(step_us)+signature+repr(windows)).encode()).hexdigest()+'.json')
    if saved.exists():
        return json.loads(saved.read_text())
    sp.load(deck)
    try:
        sp.cmd('option itl4=300 method=gear')
        sp.cmd('save '+' '.join(f'v({n})' for n in NODES))
        sp.cmd(f'tran {step_us}u {END_US}u 0 {step_us}u')
        t = np.array(sp.vector('time'))*1e6
        if t[-1] < END_US-1e-5:
            raise RuntimeError((dc_mV,switch,step_us,t[-1],sp.logs[-5:]))
        traces = {k:np.array(sp.vector(f'v({k})')) for k in NODES}
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    metrics = {}
    for node, v in traces.items():
        if not np.isfinite(v).all():
            raise ValueError(node)
        before = float(np.interp(OPEN_US-1,t,v))
        stats = {}
        for label, start, stop in windows:
            select = (t>start) & (t<stop)
            times = np.r_[start,t[select],stop]
            y = np.r_[np.interp(start,t,v),v[select],np.interp(stop,t,v)] - before
            peak = int(np.argmax(abs(y)))
            stats[label] = dict(signed_peak_V=float(y[peak]),peak_since_start_us=float(times[peak]-start),
                                min_V=float(min(y)),max_V=float(max(y)))
            if node=='speaker':
                stats[label]['transient_energy_into_8ohm_J']=float(np.trapezoid(y*y/8,times*1e-6))
        metrics[node]=dict(before_V=before,final_V=float(v[-1]),**stats)
    result = dict(pedal_DC_mV=dc_mV, transfer=switch,step_us=step_us,completed_us=float(t[-1]),
                  deck_sha256=deck_hash,nodes=metrics)
    store(saved,result)
    return result


def main(sic, diode, tlv):
    source = SIM/'return-equalizer-trim.json'
    models = checked_models(json.loads(source.read_text()),sic,diode,tlv)
    paths=(Path(__file__),Path(__file__).with_name('check_return_equalizer_trim.py'),
           Path(__file__).with_name('return_pedal_reference.py'),sic,diode,tlv,source)
    hashes={p.name:digest(p) for p in paths}
    sign=sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
    cases=((0,False),(0,True),(-10,True),(10,True))
    results={}
    with ProcessPoolExecutor(max_workers=2) as pool:
        jobs={pool.submit(case,models,dc,s,step,sign):(dc,s,step)
              for dc,s in cases for step in (1.,0.5)}
        for f in as_completed(jobs):
            k=jobs[f]; results[k]=f.result()
            print(k,results[k]['nodes']['fx_return']['after_make']['signed_peak_V'],flush=True)
    checks=[]
    for dc,sw in cases:
        a,b=[results[dc,sw,step]['nodes'] for step in (1.,.5)]
        error=max(abs(a[node][w][m]-b[node][w][m]) for node in ('fx_return','pi_g1','speaker')
                  for w in ('open_gap','after_make') for m in ('min_V','max_V'))
        checks.append(dict(pedal_DC_mV=dc, transfer=sw, receiver_PI_speaker_extrema_delta_V=error,
                           step_agreement=error<.001))
    store(SIM/'return-jack-transfer.json',dict(checkpoint='CB-416', hardware_verified=False,
        source_sha256=hashes, jack='Cliff CL1160A',jack_drawing='https://www.cliffuk.co.uk/products/jacksockets/CL1160A.pdf',
        normal_source_ohm=100,pedal_source_ohm=1000,cable_pF=500,ron_ohm=.05,roff_ohm=1e12,
        open_control_start_us=OPEN_US,plug_control_start_us=MAKE_US,stop_us=END_US,
        cases=[results[dc,sw,step] for dc,sw in cases for step in (1.,.5)],checks=checks,
        scope='Quiet zero-volt normal source. Grounded sleeve throughout. Assumed 0.5 ms break-before-make gap, no bounce or source overlap. Averaged healthy bridge, 91 pF filter, nominal winding and original loaded receiver. Observe voltages relative to pre-open level. Test covers first 4.25 ms after make. No contact timing, long-term recovery or pop-audibility qualification.'))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
