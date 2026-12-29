"""CB-452. Retry the exact omitted CB-449 sequence, with archived control comparisons."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from math import isclose
import json
from pathlib import Path
import re
import tempfile
from unittest.mock import patch

import check_return_rail_sequence as previous

SIM = previous.original.SIM
ARCHIVE = SIM / 'return-rail-sequence.json'
FIELDS = ('type', 'design', 'fault', 'fall_us', 'aux_lag_ms', 'cap_uF', 'reset_ohm', 'stop_s', 'step_us')
CARDS = ('renegade-sic.cb296', 'renegade-us1g.cb296', 'renegade-bav.cb296', 'MMBT5401.spice.txt')
GEAR = 'method=gear maxord=2 itl4=300'


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def deck_hash(deck):
    return sha256(deck.encode()).hexdigest()


def sources(models):
    archive = json.loads(ARCHIVE.read_text())
    for path in [Path(previous.__file__), Path(previous.original.__file__), SIM/'return-direct-isolation.json']:
        assert file_hash(path) == archive['input_sha256'][path.name], f'Stale source {path}'
    for card, expected_name in zip(models, CARDS, strict=True):
        assert file_hash(card) == archive['input_sha256'][expected_name], f'Unreviewed model {card}'
    target, = [r for r in archive['faults'] if not r['complete']]
    # Identify the named fault rather than silently following a future incomplete case.
    assert tuple(target[k] for k in FIELDS) == ('fault','dual_reset','all_local_feeds',1,-10,376,.25,5,50)
    neighbor, = [r for r in archive['faults'] if r['fall_us']==8 and all(r[k]==target[k] for k in FIELDS if k!='fall_us')]
    earlier, = [r for r in archive['faults'] if r['design']=='control' and r['fault']=='shared_both']
    return target, neighbor, earlier


def calculate(args):
    label, record, models, step, options = args
    job = {k:record[k] for k in FIELDS}
    deck = previous.operating_deck(models,job)
    assert deck_hash(deck)==record['deck_sha256'], f'Physical deck drift in {label}'
    # Only a simulation option line and the tran maximum step may differ from CB-449.
    job['step_us'] = step
    assert previous.operating_deck(models,job)==deck
    line = f'.options {options}\n' if options else ''
    solver_deck = previous.original.CHANGE(deck,'.end',line+'.end') if options else deck
    if options:
        assert solver_deck.replace(line+'.end','.end')==deck
    with patch.object(previous,'operating_deck',return_value=solver_deck):
        row = previous.calculate_fault(models,job)
    return dict(label=label,original_deck_sha256=deck_hash(deck),appended_solver_options=options,
                declared_tran=f"tran 1u {job['stop_s']} 0 {step}u",**row)


def compare(row, reference):
    # Tolerances screen decision-significant agreement. All signed differences stay in the receipt.
    keys = {'first_reverse_span_s_after_loss':.00025, 'operating_window_departure_s_after_loss':.00025,
            'maximum_differential_V':.02, 'peak_receiver_departure_V':.01}
    test = {k:dict(signed_difference=row[k]-reference[k],tolerance=tolerance) for k,tolerance in keys.items()}
    for i, name in enumerate(('minimum_span_V','maximum_span_V')):
        test[name] = dict(signed_difference=row['span_range_V'][i]-reference['span_range_V'][i],tolerance=.005)
    for i, name in enumerate(('minimum_lower_input_margin_V','minimum_upper_input_margin_V')):
        test[name] = dict(signed_difference=row['smallest_individual_margin_V'][i]-reference['smallest_individual_margin_V'][i],tolerance=.01)
    return {k:{**d,'within_tolerance':abs(d['signed_difference'])<=d['tolerance']} for k,d in test.items()}


def main(models, cache):
    target, neighbor, earlier = sources(models)
    cases = [('original_repeat',target,50,''),('gear_50us',target,50,GEAR),
             ('gear_20us',target,20,GEAR),('gear_25us_tighter',target,25,GEAR+' reltol=.0008'),
             ('gear_40us',target,40,GEAR),('nearby_8us_loss',neighbor,50,GEAR),
             ('archived_shared_feeds',earlier,1,GEAR)]
    jobs = [(name,case,models,step,opts) for name,case,step,opts in cases]
    # Crash-safe temporary evidence avoids re-solving long, already verified cases when printing a receipt.
    cache.mkdir(parents=True,exist_ok=True)
    signature=sha256((file_hash(Path(__file__))+file_hash(ARCHIVE)+''.join(file_hash(m) for m in models)).encode()).hexdigest()
    with ProcessPoolExecutor(max_workers=4,max_tasks_per_child=1) as pool:
        pending={}
        results=[]
        for job in jobs:
            name=job[0]; tmp=cache/(signature+'-'+name+'.json')
            if tmp.exists():
                results.append(json.loads(tmp.read_text()))
            else:
                pending[name]=(pool.submit(calculate,job),tmp)
        for name,(future,dest) in pending.items():
            row=future.result();partial=dest.with_suffix('.partial');partial.write_text(json.dumps(row,allow_nan=False));partial.replace(dest)
            print(name, row['complete'], row.get('samples'), row.get('end_s'),flush=True)
            results.append(row)
    results.sort(key=lambda r:next(i for i,c in enumerate(cases) if c[0]==r['label']))
    by_name={r['label']:r for r in results}
    old = by_name['original_repeat']
    assert not old['complete'] and len(old['attempts'])==len(target['attempts'])==3
    for a,b in zip(old['attempts'],target['attempts'],strict=True):
        assert a['deck_sha256']==b['deck_sha256'] and abs(a['end_s']-b['end_s'])<1e-10
    accepted=[by_name[n] for n in ('gear_50us','gear_20us','gear_25us_tighter')]
    controls=[by_name[n] for n in ('nearby_8us_loss','archived_shared_feeds')]
    for r in [*accepted,*controls]:
        assert r['complete'] and isclose(r['end_s'],r['stop_s'],rel_tol=1e-9,abs_tol=1e-12) and r['samples']>100000, (r['label'], r.get('end_s'),r.get('samples'),r['attempts'])
        assert isclose(r['attempts'][0]['end_s'],r['stop_s'],rel_tol=1e-9,abs_tol=1e-12)
    comparisons={r['label']:compare(r,ref) for r,ref in zip(controls,(neighbor,earlier),strict=True)}
    comparisons.update({r['label']+'_vs_50us':compare(r,accepted[0]) for r in accepted[1:]})
    deck=previous.operating_deck(models,{k:target[k] for k in FIELDS})
    includes=[Path(p) for p in re.findall(r'^\.include "([^"]+)"',deck,re.IGNORECASE|re.MULTILINE)]
    root=SIM.parents[2]
    inputs=[Path(__file__),Path(previous.__file__),Path(previous.original.__file__),ARCHIVE,SIM/'return-direct-isolation.json',
            SIM.parent/'tools/spice_runtime.py',*includes]
    record=dict(checkpoint='CB-452',method='Transient replay and crosschecks on ngspice 45.2. All times for events are seconds after initial loss at 0.001 s. This is a numerical rerun, with no new physical observations.',
        original_fault='Two local rail stores of 376 uF and the CB-449 bilateral 0.25 ohm ideal reset. External +15 V and -15 V fall in 1 us at t=1 ms, +320 V falls in 1 us at t=11 ms. Original 85 C and charged initialization. All signal, component, source and capacitor statements are identical to the saved deck.',
        comparison_basis='Original CB-449 processing and node/current selection. Rail span = positive pin minus negative pin. The common-mode operating window uses 12 V to each rail and the 20 V minimum operating span. The 25 us run also tightens relative tolerance from 0.001 to 0.0008. The case marked 40 us retains any early solver stops and their end times.',
        controls='The 8 us loss is the otherwise identical 376 uF / -10 ms sequence. The CB-444 baseline with no new reserve pair or reset drops +320 V and -15 V, holds +15 V and runs for 0.175 s. Both comparisons use fresh Gear results against the original CB-449 values.',
        physical_limit='The PA340 macro retains a 1.13 mA internal rail current at zero supply. The reset switch and its blackout drive are ideal. Late reversed pins in this model cannot establish scope readings, collapse currents, silicon damage or usable protection in hardware. Preserve the alternate-driver hold until actual PA supply pins, both inputs, mute/reset timing and available reset drive have been checked through loss of power.',
        hardware_verified=False,prior_record_modified=False,physical_models_changed=False,
        sources={'PA340_Rev_D':'https://www.apexanalog.com/resources/products/pa340u.pdf','manufacturer_model':'https://www.apexanalog.com/resources/spicemodels/PA340.zip'},
        input_sha256={str(p.relative_to(root)):file_hash(p) for p in inputs},
        model_sha256={name:file_hash(p) for name,p in zip(CARDS,models,strict=True)},
        completed_target_settings=[r['label'] for r in accepted],completed_controls=len(controls),
        all_comparison_metrics_within_tolerance=all(m['within_tolerance'] for d in comparisons.values() for m in d.values()),
        comparisons=comparisons,runs=results)
    out=SIM/'return-rail-loss-retry.json'; tmp=out.with_suffix('.partial')
    tmp.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n');tmp.replace(out)
    print('CB-452 full target runs:',len(accepted),'control runs:',len(controls),'all comparisons within tolerance:',record['all_comparison_metrics_within_tolerance'])


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models',type=Path,nargs=4,help='Same four cards, in CB-449 order: SiC, US1G, BAV, MMBT5401')
    parser.add_argument('--cache',type=Path,help='Optional cache in a temporary working directory')
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as scratch:
        main(tuple(args.models),args.cache or Path(scratch))
