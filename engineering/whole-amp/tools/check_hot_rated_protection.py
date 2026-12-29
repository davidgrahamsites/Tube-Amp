"""Match hot 8-ohm power and check the calibrated main-winding trip on the same waveform."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from check_output_copper_drive import SIM, baseline, replay_winding
from check_output_idle_point import at_idle
from check_loaded_return_mix import change
from check_protected_mains_output import assess
from check_speaker_resonance_load import set_magnetics, winding_element
from check_winding_sensor_margin import capture


def candidate(deck, winding):
    # Only the matched 8-ohm position carries load. Preserve hot copper, the 4-ohm
    # feedback lead and the original C22. No closed 16-ohm external branch.
    deck = set_magnetics(deck,(winding['lm_H'],winding['leak_H']))
    deck = winding_element(deck,'CPR',winding['cap_pF']*1e-12)
    return change(deck,'Rtrim bias_out bias_min 25000','Rtrim bias_out bias_min 21000')


def driven_deck(deck, drive):
    applied, count = re.subn(r'(?m)^(Bsource PICKUP 0 V=)[^*]+',rf'\g<1>{drive/1000}',deck)
    assert count == 1
    return applied


def verify_saved(row, original, models, xml, winding, calibration):
    last = row['attempts'][-1]
    def digest(deck, end, *_):
        applied = driven_deck(candidate(deck,winding),last['input_mVpk'])
        return dict(deck_sha256=sha256(applied.encode()).hexdigest())
    rebuilt = replay_winding(original,'hot_copper',models,xml,digest)['trace']['deck_sha256']
    assert rebuilt==last['deck_sha256']
    params = dict(original['params'],drive_mVpk=last['input_mVpk'])
    trace = dict(hz=row['assessment']['Hz'],steady_block_checked=True,results=row['calibrated_input_cases'],
                 speaker={k:last[k] for k in ('power_W','distortion_pct')})
    checked, = assess([dict(params=params,trace=trace,deck_sha256=rebuilt)],calibration)
    assert checked==row['assessment']


def check_idle(original, models, xml, winding):
    assert original['params']['screen_feeds_ohm']==[1874,1874]
    def probe(deck, end, *copper):
        return at_idle(candidate(deck,winding),end,*copper,include_power=True)
    result = replay_winding(original,'hot_copper',models,xml,probe)
    return dict(mains_V=original['mains_V'],**result['trace'])


def check_case(original, models, xml, winding, calibration, seed_mV):
    params = original['params']
    def check(deck, end, *_):
        deck = candidate(deck,winding)
        attempts = []
        drive = seed_mV
        for _ in range(4):
            applied = driven_deck(deck,drive)
            tested = dict(params,drive_mVpk=drive)
            trace = capture(applied,end,tested,speaker_check=True,require_power_match=True)
            now = dict(input_mVpk=drive,deck_sha256=sha256(applied.encode()).hexdigest(),**trace['speaker'])
            attempts.append(now)
            print(original['mains_V'],drive,now['power_W'],now['distortion_pct'],flush=True)
            if not trace.get('needs_power_match'):
                rating, = assess([dict(params=tested,trace=trace,deck_sha256=now['deck_sha256'])],calibration)
                return dict(mains_V=original['mains_V'],matched=True,attempts=attempts,assessment=rating,
                            calibrated_input_cases=trace['results'])
            slope = 2.35 if params['line']==.9 else 5.8
            if len(attempts)>1:
                prev = attempts[-2]
                local_slope = (now['power_W']-prev['power_W'])/(drive-prev['input_mVpk'])
                if .3<local_slope<15:
                    slope = local_slope
            drive += (25-now['power_W'])/slope
        return dict(mains_V=original['mains_V'],matched=False,attempts=attempts)
    return replay_winding(original,'hot_copper',models,xml,check)['trace']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav','us1m'):
        parser.add_argument(name)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--idle',action='store_true',help='Measure idle current and dissipation at all six mains inputs.')
    group.add_argument('--nominal-high',action='store_true',help='Match rated output at nominal and high mains.')
    parser.add_argument('--resume',action='store_true',help='Verify and retain completed rated-power cases before running missing lines.')
    args = parser.parse_args()
    if args.idle and args.resume:
        parser.error('--resume applies to loaded, calibrated rated-power runs.')
    models = (args.sic,args.us1g,args.bav,args.us1m)
    names = ('preamp-winding-restart.json','candidate-feedback.json','winding-calibration.json')
    sources = [SIM/n for n in names]
    previous, feedback, calibration = [json.loads(p.read_text()) for p in sources]
    winding, = [r for r in feedback['families'] if r['accepted'] and r['tap']==8 and r['cap_pF']==75]
    rows = [r for r in previous['rows'] if r['params']['preload_ohm']==96900]
    # First probes returned 25.0875 W at 8.760 mV and 25.0129 W at 8.770 mV.
    # These corrected starting amplitudes shorten a replay of the full startup.
    seeds = {108:8.723,198:8.765}
    expected = [108,120,132,198,220,242]
    if args.nominal_high:
        rows = [r for r in rows if r['params']['line']>=1]
        seeds = {r['mains_V']:r['params']['drive_mVpk'] for r in rows}
        expected = [120,132,220,242]
    elif not args.idle:
        rows = [r for r in rows if r['params']['line']==.9]
        expected = sorted(seeds)
    assert sorted(round(r['mains_V']) for r in rows)==expected
    record = dict(checkpoint='CB-368',hardware_verified=False,complete=False,trim_ohm=21000,winding=winding,
                  source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in sources},
                  scope='Two low mains, 8-ohm load, original feedback, 60 C assumed equal copper rise. '
                        'Protective thresholds, calibrated indication and steady periodic extension follow CB-354.',
                  rows=[])
    output = SIM/'hot-rated-protection.json'
    if args.idle:
        output = SIM/'hot-bias-idle.json'
        record['scope'] = 'Silent input, 21 kΩ trim, powered rails and 8 Ω graph-fit winding. Six mains inputs. Copper held at the same assumed hot resistance.'
    elif args.nominal_high:
        output = SIM/'hot-rated-protection-nominal-high.json'
        record['scope'] = 'Four nominal and high mains inputs, same 8-ohm load, original feedback, 21 kΩ adjustment, hot copper and calibrated trip as the two low-line cases.'
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([baseline.amp.loop.CLI,'sch','export','netlist','--format','kicadxml',
                        '-o',xml,str(baseline.amp.BOARD)],check=True)
        existing = {}
        if args.resume and output.exists():
            prior = json.loads(output.read_text())
            assert all(prior[k]==record[k] for k in ('checkpoint','hardware_verified','scope','trim_ohm','winding','source_sha256'))
            by_line = {round(r['mains_V']):r for r in rows}
            for saved in prior['rows']:
                line = round(saved['mains_V'])
                assert line in by_line and line not in existing
                if saved['matched']:
                    verify_saved(saved,by_line[line],models,xml,winding,calibration)
                    existing[line] = saved
            record['rows'] = sorted(existing.values(),key=lambda r:r['mains_V'])
            if len(existing)==len(rows):
                return
        # A matched 60 Hz run provides a close starting drive for the equivalent
        # 50 Hz setting. Preserve the original six-mains model's drive difference.
        batches = [rows]
        if args.nominal_high:
            batches = [[r for r in rows if r['params']['selector_V']==selector] for selector in (120,220)]
        with ProcessPoolExecutor(max_workers=2) as pool:
            for batch in batches:
                pending = []
                for r in batch:
                    line = round(r['mains_V'])
                    if line in existing:
                        continue
                    if args.idle:
                        pending.append(pool.submit(check_idle,r,models,xml,winding))
                        continue
                    seed = seeds[r['mains_V']]
                    sister = {220:120,242:132}.get(line) if args.nominal_high else None
                    if sister in existing and existing[sister]['matched']:
                        seed += existing[sister]['assessment']['input_mVpk']-seeds[sister]
                    pending.append(pool.submit(check_case,r,models,xml,winding,calibration,seed))
                for future in as_completed(pending):
                    result = future.result()
                    existing[round(result['mains_V'])] = result
                    record['rows'] = sorted(existing.values(),key=lambda r:r['mains_V'])
                    record['complete'] = len(record['rows'])==len(rows)
                    partial = output.with_suffix('.partial')
                    partial.write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')
                    partial.replace(output)


if __name__=='__main__':
    main()
