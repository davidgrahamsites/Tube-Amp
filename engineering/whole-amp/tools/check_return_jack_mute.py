"""CB-417. Test the existing return shunts across quiet plug insertion and release."""

from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
import sys

from check_return_bridge_waveform import change, SIM
from check_return_jack_transfer import END_US, MAKE_US, OPEN_US, jack_deck, observe_transfer
from check_return_playing_matrix import digest, store
from return_pedal_reference import checked_models

RELEASE_US = MAKE_US + 1000.0
CASES = ((0, False),(-10,False),(10,False),(0,True),(-10,True),(10,True))
WINDOWS = (('open_gap',OPEN_US,MAKE_US),('after_make',MAKE_US,RELEASE_US),
           ('release_window',RELEASE_US,END_US))


def replay(models, dc_mV, release, step_us, signature):
    deck = jack_deck(models,dc_mV,True)
    for suffix in ('','B20'):
        source = f'Vctl13{suffix} cmd13{suffix} island13{suffix}'
        command = f'PWL(0 0 {RELEASE_US}u 0 {RELEASE_US+.05}u -18)' if release else '0'
        deck = change(deck,source+' -18',source+' '+command)
    row=observe_transfer(deck,dc_mV,True,step_us,signature,WINDOWS)
    return dict(release=release,**row)


def main(sic, diode, tlv):
    previous=SIM/'return-jack-transfer.json'
    baseline=json.loads(previous.read_text())
    ref=SIM/'return-equalizer-trim.json'
    models=checked_models(json.loads(ref.read_text()),sic,diode,tlv)
    paths=(Path(__file__),Path(__file__).with_name('check_return_jack_transfer.py'),
           Path(__file__).with_name('return_pedal_reference.py'),sic,diode,tlv,ref)
    hashes={p.name:digest(p) for p in paths}
    signature=sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
    results={}
    incomplete=[]
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs={pool.submit(replay,models,dc,release,step,signature):(dc,release,step)
              for dc,release in CASES for step in (.5,.25)}
        for f in as_completed(jobs):
            k=jobs[f]
            try:
                results[k]=f.result()
            except RuntimeError as error:
                details=error.args[0]
                if not isinstance(details,tuple) or len(details)!=5:
                    raise
                incomplete.append(dict(pedal_DC_mV=k[0],release=k[1],step_us=k[2],
                                       last_time_us=float(details[3]),solver_message=details[4][-2:]))
                print(k, 'incomplete at', details[3], 'us',flush=True)
                continue
            print(k,results[k]['nodes']['speaker']['release_window']['signed_peak_V'],flush=True)
    def peak(row,node):
        return max(abs(row['nodes'][node][name]['signed_peak_V']) for name,_,_ in WINDOWS)
    checks=[]
    for dc,release in CASES:
        if any((dc,release,step) not in results for step in (.5,.25)):
            checks.append(dict(pedal_DC_mV=dc,release=release,step_agreement=None,
                               verified=False))
            continue
        a,b=[results[dc,release,step] for step in (.5,.25)]
        error=max(abs(a['nodes'][n][w][m]-b['nodes'][n][w][m])
                  for n in ('fx_return','pi_g1','speaker') for w,_,_ in WINDOWS for m in ('min_V','max_V'))
        reference=next(r for r in baseline['cases'] if r['pedal_DC_mV']==dc and r['transfer'] and r['step_us']==.5)
        ordinary=max(abs(reference['nodes']['speaker'][n]['signed_peak_V']) for n in ('open_gap','after_make'))
        checks.append(dict(pedal_DC_mV=dc,release=release,JR1_peak_V=peak(b,'fx_return'),
                           PI_grid_peak_V=peak(b,'pi_g1'),speaker_peak_V=peak(b,'speaker'),
                           unmuted_speaker_peak_V=ordinary,extrema_step_difference_V=error,step_agreement=error<.001,verified=error<.001))
    # The CB-416 control values, consumed here, are pinned separately from the source model.
    hashes[previous.name]=digest(previous)
    store(SIM/'return-jack-mute.json',dict(checkpoint='CB-417',hardware_verified=False,source_sha256=hashes,
          command_release_us=RELEASE_US,command_edge_us=.05,make_us=MAKE_US,stop_us=END_US,
          cases=[results[k] for k in sorted(results)],checks=checks,
          incomplete=sorted(incomplete,key=lambda r:(r['pedal_DC_mV'],r['release'],r['step_us'])),
          scope='Both actual modeled shunts start engaged before the normal opens. Remain engaged or impose release 1 ms after plug closure. No automatic plug detection, sequencer, or switch timing established. Ideal 0 to -18 V local gate commands. 8 ohm resistive speaker load; limited to this quiet insertion and 5 ms record.'))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
