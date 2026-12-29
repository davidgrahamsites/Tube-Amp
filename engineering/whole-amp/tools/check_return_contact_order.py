"""Check removal, insertion and uncertain contact order on the native normalled effects return."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
import sys

from check_return_jack_transfer import (OPEN_US, MAKE_US, END_US, SIM, change, checked_models,
                                        jack_deck, observe_transfer, contact_control)
from check_return_playing_matrix import digest, store

WINDOWS = (('transfer', OPEN_US, MAKE_US), ('after', MAKE_US, END_US))
STEPS = (1., .5)


def run(models, direction, overlap, dc, step, signature):
    # jack_deck puts the cable capacitance on the pedal side for both directions.
    deck = jack_deck(models,dc,True)
    inserting = direction == 'insert'
    normal_edge = OPEN_US if inserting != overlap else MAKE_US
    plug_edge = MAKE_US if inserting != overlap else OPEN_US
    deck = change(deck,contact_control('nctl416',OPEN_US,1,0),
                  contact_control('nctl416',normal_edge,int(inserting),int(not inserting)))
    deck = change(deck,contact_control('pctl416',MAKE_US,0,1),
                  contact_control('pctl416',plug_edge,int(not inserting),int(inserting)))
    row = observe_transfer(deck,dc,True,step,signature,WINDOWS)
    return dict(direction=direction,overlap=overlap,**row)


def main(paths):
    source = SIM/'return-equalizer-trim.json'
    old_file = SIM/'return-jack-transfer.json'
    baseline = json.loads(old_file.read_text())
    models = checked_models(json.loads(source.read_text()), *paths)
    owners = (Path(__file__),Path(__file__).with_name('check_return_jack_transfer.py'),source,old_file,*paths)
    hashes = {p.name:digest(p) for p in owners}
    # observe_transfer already keys on the full deck, window list and step.
    # Pin the observer separately so refinements can reuse prior physical runs.
    sig = hashes['check_return_jack_transfer.py']
    conditions = [(d,o,dc) for d in ('insert','remove') for o in (False,True) for dc in (0,-10,10)]
    rows = {}
    with ProcessPoolExecutor(max_workers=3) as pool:
        jobs = {pool.submit(run,models,*condition,step,sig):(*condition,step)
                for condition in conditions for step in STEPS}
        for job in as_completed(jobs):
            key = jobs[job]
            rows[key] = job.result()
            print(key,rows[key]['nodes']['speaker']['after']['signed_peak_V'],flush=True)
    checks = []
    for direction,overlap,dc in conditions:
        a,b = [rows[direction,overlap,dc,h]['nodes'] for h in STEPS]
        coords = [(n,w,side) for n in ('fx_return','pi_g1','speaker')
                  for w,_,_ in WINDOWS for side in ('min_V','max_V')]
        def difference(first, second):
            return max(abs(first[n][w][side]-second[n][w][side]) for n,w,side in coords)
        delta = difference(a,b)
        comparisons = [dict(steps_us=list(STEPS),extrema_delta_V=delta)]
        last_step = STEPS[-1]
        for fine_step in (.25,.125):
            if delta < .001:
                break
            fine = run(models,direction,overlap,dc,fine_step,sig)
            rows[direction,overlap,dc,fine_step] = fine
            delta = difference(b,fine['nodes'])
            comparisons.append(dict(steps_us=[last_step,fine_step],extrema_delta_V=delta))
            b,last_step = fine['nodes'],fine_step
        row = dict(direction=direction,overlap=overlap,pedal_DC_mV=dc,extrema_delta_V=delta,
                   comparisons=comparisons,finest_step_us=last_step)
        if direction=='insert' and not overlap:
            old = next(r['nodes'] for r in baseline['cases']
                       if r['transfer'] and r['pedal_DC_mV']==dc and r['step_us']==STEPS[-1])
            windows = {'transfer':'open_gap','after':'after_make'}
            row['CB416_control_delta_V'] = max(abs(b[n][w][side]-old[n][windows[w]][side]) for n,w,side in coords)
        row['verified'] = max(delta,row.get('CB416_control_delta_V',0)) < .001
        checks.append(row)
    store(SIM/'return-contact-order.json',dict(checkpoint='CB-420',hardware_verified=False,
        source_sha256=hashes,first_contact_command_us=OPEN_US,second_contact_command_us=MAKE_US,end_us=END_US,
        checks=checks,cases=[rows[k] for k in sorted(rows)],
        scope='Powered and settled sources, grounded sleeve, no bounce or audio, fixed 0.5 ms gap or overlap, '
              '100 ohm silent normal source, 1 kohm pedal with ±10 or 0 mV DC, 500 pF plug-side cable. '
              'Enabled averaged bridge and open receiver shunts. All excursions relative to each pre-motion bias. '
              'Window includes 4.25 ms after the second contact.'))


if __name__=='__main__':
    main(list(map(Path,sys.argv[1:])))
