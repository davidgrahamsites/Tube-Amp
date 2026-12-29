"""CB-418. Refine the three release extrema while preserving the original 1 mV criterion."""

from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
import sys

from check_return_release_charge import SIM, WINDOWS, checked_models, digest, extrema_delta, run, store


def main(sic,diode,tlv):
    tools=Path(__file__).resolve().parent
    source=SIM/'return-equalizer-trim.json'
    models=checked_models(json.loads(source.read_text()),sic,diode,tlv)
    inputs=(Path(__file__),tools/'check_return_release_charge.py',tools/'check_return_jack_transfer.py',
            tools/'check_return_jack_mute.py',tools/'return_pedal_reference.py',sic,diode,tlv,source,SIM/'return-jack-mute.json')
    hashes={p.name:digest(p) for p in inputs}
    signature=sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
    jobs=[(dc,step) for dc in (0,-10,10) for step in (.125,.0625)]
    rows={}
    with ProcessPoolExecutor(max_workers=4) as pool:
        futures={pool.submit(run,models,dc,True,step,signature):(dc,step) for dc,step in jobs}
        for f in as_completed(futures):
            k=futures[f];rows[k]=f.result()
            print(k,rows[k]['nodes']['speaker']['release_window']['signed_peak_V'],flush=True)
    original=SIM/'return-release-charge.json'
    hashes[original.name]=digest(original)
    previous=json.loads(original.read_text());checks=[]
    for dc in (0,-10,10):
        a,b=[rows[dc,s] for s in (.125,.0625)]
        old=next(r for r in previous['cases'] if r['pedal_DC_mV']==dc and r['release'] and r['step_us']==.25)
        control=next(r for r in previous['checks'] if r['pedal_DC_mV']==dc)
        windows=[w for w,_,_ in WINDOWS]
        delta=extrema_delta(a,b,windows)
        checks.append(dict(pedal_DC_mV=dc,comparison_steps_us=[.125,.0625],
                           coarser_025_to_0125_delta_V=extrema_delta(old,a,windows),
                           extrema_step_delta_V=delta,held_model_agreement_V=control['held_model_agreement_V'],
                           before_release_agreement_V=control['before_release_agreement_V'],
                           verified=max(delta,control['held_model_agreement_V'],control['before_release_agreement_V'])<.001,
                           release_peak_V={n:b['nodes'][n]['release_window']['signed_peak_V'] for n in ('fx_return','pi_g1','speaker')}))
    store(SIM/'return-release-charge-refinement.json',dict(checkpoint='CB-418 refinement',hardware_verified=False,
          source_sha256=hashes,checks=checks,cases=[rows[k] for k in jobs],
          scope='Same circuit and 1 mV maximum absolute extrema difference as the original charge-form check.'))
    print(checks,flush=True)


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
