"""CB-418. Replay J4 mute release with the supplier's two-terminal charge equations."""

from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from check_return_jack_mute import RELEASE_US, WINDOWS, SIM, change, checked_models, jack_deck, observe_transfer
from check_return_playing_matrix import digest, store


def use_terminal_charge(deck):
    # E: V(a,m)=V(a,g)-Q(V)/C0, followed by C0 from m to g.
    # Thus V(m,g)=Q(V)/C0 and the current from a to g is dQ/dt.
    # Match each original expression and preserve it verbatim, including its limits.
    for family, terminal in (('gs','s'),('gd','d')):
        for index in (1,2):
            pattern=(rf'^E{index} {terminal} m{index} value=\{{v\({terminal},g\)-'
                     rf'(Q{family}{index}\(.*?\))/\(c0\)\}}[ \t]*\n'
                     rf'C0{index} m{index} g \{{c0\}}[ \t]*$')
            deck,count=re.subn(pattern,lambda m:f"Ccharge{index} {terminal} g Q='{m[1]}'",
                               deck,flags=re.M)
            if count!=2:
                raise ValueError(f'Expected both JFET instances for Q{family}{index}, found {count}')
    return deck


def run(models,dc_mV,release,step_us,signature):
    deck=use_terminal_charge(jack_deck(models,dc_mV,True))
    for suffix in ('','B20'):
        source=f'Vctl13{suffix} cmd13{suffix} island13{suffix}'
        command=f'PWL(0 0 {RELEASE_US}u 0 {RELEASE_US+.05}u -18)' if release else '0'
        deck=change(deck,source+' -18',source+' '+command)
    row=observe_transfer(deck,dc_mV,True,step_us,signature,WINDOWS)
    return dict(release=release,**row)


def extrema_delta(a,b,windows):
    return max(abs(a['nodes'][node][window][m]-b['nodes'][node][window][m])
               for node in ('fx_return','pi_g1','speaker') for window in windows for m in ('min_V','max_V'))


def main(sic,diode,tlv):
    held=SIM/'return-jack-mute.json'
    source=SIM/'return-equalizer-trim.json'
    models=checked_models(json.loads(source.read_text()),sic,diode,tlv)
    baseline=json.loads(held.read_text())
    paths=(Path(__file__),Path(__file__).with_name('check_return_jack_mute.py'),
           Path(__file__).with_name('check_return_jack_transfer.py'),
           Path(__file__).with_name('return_pedal_reference.py'),sic,diode,tlv,source,held)
    hashes={p.name:digest(p) for p in paths}
    signature=sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
    jobs=[(dc,True,step) for dc in (0,-10,10) for step in (.5,.25)]
    jobs.extend((dc,False,.25) for dc in (0,-10,10))
    results={};incomplete=[]
    with ProcessPoolExecutor(max_workers=4) as pool:
        futures={pool.submit(run,models,*key,signature):key for key in jobs}
        for f in as_completed(futures):
            k=futures[f]
            try:
                results[k]=f.result()
            except RuntimeError as error:
                details=error.args[0]
                if not isinstance(details,tuple) or len(details)!=5:raise
                incomplete.append(dict(pedal_DC_mV=k[0],release=k[1],step_us=k[2],
                                       last_time_us=float(details[3]),solver_message=details[4][-2:]))
                print(k,'incomplete',details[3],flush=True)
                continue
            print(k,results[k]['nodes']['speaker']['release_window']['signed_peak_V'],flush=True)
    checks=[]
    for dc in (0,-10,10):
        if any((dc,r,s) not in results for r,s in ((True,.5),(True,.25),(False,.25))):
            checks.append(dict(pedal_DC_mV=dc,verified=False))
            continue
        a,b=results[dc,True,.5],results[dc,True,.25]
        original=next(r for r in baseline['cases'] if r['pedal_DC_mV']==dc and not r['release'] and r['step_us']==.25)
        intervals=[label for label,_,_ in WINDOWS]
        delta=extrema_delta(a,b,intervals)
        control=extrema_delta(original,results[dc,False,.25],intervals)
        pre=extrema_delta(original,b,intervals[:2])
        checks.append(dict(pedal_DC_mV=dc,extrema_step_delta_V=delta,
                           held_model_agreement_V=control,before_release_agreement_V=pre,
                           release_peak_V={node:b['nodes'][node]['release_window']['signed_peak_V'] for node in ('fx_return','pi_g1','speaker')},
                           verified=max(delta,control,pre)<.001))
    store(SIM/'return-release-charge.json',dict(checkpoint='CB-418',hardware_verified=False,
          source_sha256=hashes,cases=[results[k] for k in jobs if k in results],checks=checks,incomplete=incomplete,
          scope='Same gate commands and component equations as CB-417. Four source/capacitor charge branches per JFET use Q(V) directly. No added leakage path or series gate resistor. Internal numerical node shunts on removed auxiliary nodes disappear. Healthy-rail, quiet insertion only.'))
    print(checks,flush=True)


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
