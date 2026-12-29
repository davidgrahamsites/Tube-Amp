"""Check the winding detector with both preamp guards and the fitted screen resistors."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_loaded_trip_response import attach, cases
from check_output_shutdown import evaluate
from check_preamp_guard_audio import SELECTED_FEEDS, SIM, amp, attach as preamp_supply, read_model
from check_winding_sensor_margin import capture

THRESHOLDS=(.268,.271,.272,.273,.274,.275)


def replay(params,models,xml,diode):
    params=dict(params)
    feeds=params['screen_feeds_ohm']
    supply=partial(preamp_supply,diode=diode,screen_feeds=feeds,monitor_supply='independent',
                   preload_ohm=params.get('preload_ohm'))
    rated=params['name']=='rated'
    take=partial(capture,params=params,threshold_trials=THRESHOLDS,speaker_check=rated,require_power_match=rated)
    attempts=[]
    for _ in range(4 if rated else 1):
        job=(models[:2],xml,models[2],params['name'],params['selector_V'],params['line'],
             params['drive_mVpk'],params['short_B'],None)
        row=evaluate(job,duration=params['end_s'],screen_resistance=1800,
                     extra_network=partial(attach,params=params,diode=diode,supply=supply),probe=take)
        trace=row.get('trace',{})
        if not rated or 'speaker' not in trace:
            break
        attempts.append(dict(input_mVpk=params['drive_mVpk'],deck_sha256=row['deck_sha256'],**trace['speaker']))
        if not trace.get('needs_power_match') or len(attempts)==4:
            break
        slope=2.8
        if len(attempts)>1:
            prev,now=attempts[-2:]
            derived=(now['power_W']-prev['power_W'])/(now['input_mVpk']-prev['input_mVpk'])
            if .3<derived<12:
                slope=derived
        params['drive_mVpk']+=(25.-trace['speaker']['power_W'])/slope
    print(params['name'],params['selector_V'],feeds,row.get('unresolved',''),flush=True)
    return dict(params=params,drive_matching=attempts,**row)


def sources(group):
    baseline=cases()
    if group=='restart':
        # Reuse the matched six mains inputs. Vary both resistance endpoints.
        previous=json.loads((SIM/'protected-mains-output.json').read_text())
        envelopes=json.loads((SIM/'preamp-low-sense.json').read_text())['audio_load_bounds_ohm']
        rows=[]
        for item,load in product(previous['rows'],envelopes):
            base=next(p for p in baseline if p['name']=='rated' and p['selector_V']==item['selector_V'])
            rows.append(dict(base,screen_feeds_ohm=[max(SELECTED_FEEDS)]*2,
                             drive_mVpk=item['input_mVpk'],line=item['line_fraction'],
                             preload_ohm=load,width=6.,end_s=4.8))
        return rows
    if group=='overload':
        return [dict(r,screen_feeds_ohm=[SELECTED_FEEDS[0]]*2) for r in baseline if r['name']!='rated']
    if group=='mains':
        audio=json.loads((SIM/'preamp-both-mains-audio.json').read_text())
        rows=[]
        for r in audio['rows']:
            base=next(p for p in baseline if p['name']=='rated' and p['selector_V']==r['selector_V'])
            rows.append(dict(base,screen_feeds_ohm=[r['feed_A_ohm'],r['feed_B_ohm']],
                             drive_mVpk=r['attempts'][-1]['input_mVpk'],line=r['line'],width=6.,end_s=4.8))
        return rows
    # Initial guesses only. Match the actual speaker power again with the CT
    # shunt installed. A few hundredths of a watt matters near the limit.
    seeds={120:(8.80,8.85,8.85,8.91),220:(8.84,8.90,8.90,8.95)}
    rows=[]
    for selector,levels in seeds.items():
        base=next(r for r in baseline if r['name']=='rated' and r['selector_V']==selector)
        for feeds,drive in zip(product(SELECTED_FEEDS,repeat=2),levels,strict=True):
            rows.append(dict(base,screen_feeds_ohm=list(feeds),drive_mVpk=drive,width=6.,end_s=4.8))
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ('sic','us1g','bav','us1m'):
        parser.add_argument(k)
    parser.add_argument('group',choices=('rated','overload','mains','restart'))
    args=parser.parse_args()
    with TemporaryDirectory() as temp,ProcessPoolExecutor(max_workers=3) as pool:
        xml=str(Path(temp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        solve=partial(replay,models=(args.sic,args.us1g,args.bav),xml=xml,diode=read_model(args.us1m))
        rows=list(pool.map(solve,sources(args.group)))
    result=dict(checkpoint='CB-350' if args.group=='mains' else 'CB-346',
                group=args.group,hardware_verified=False,thresholds_A=THRESHOLDS,rows=rows,
                scope='The 100 milliohm centre-tap shunt is present in the coupled amplifier. The rated group '
                      'matches actual speaker power with the sensing circuit installed. The overload '
                      'group uses the lower selected screen resistance on both valves. Sampled converter gain, '
                      'offset, filter, sampling phase and heater timing follow CB-319. Winding temperatures and '
                      'physical cutoff delays remain prototype checks.')
    if args.group=='mains':
        result['scope']='Nominal and high mains at rated power, with the 0.100 ohm shunt and the CB-346 sensor in the circuit. Match each speaker load again. Evaluate both indicated winding filters including the steady one-second bound. These are simulated conditions.'
    if args.group=='restart':
        result.update(checkpoint='CB-354',scope='Both ends of the installed discharge-detector load envelope at all six mains conditions. Includes the centre-tap shunt and transformer current protection. The bounds apply to the intact two-leg preload.')
    (SIM/f'preamp-winding-{args.group}.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
