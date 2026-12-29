"""Check matched speaker power and both winding trip channels at six mains voltages."""
import argparse
from hashlib import sha256
import json
from pathlib import Path


SIM = Path(__file__).resolve().parents[1] / 'simulation'


def assess(cases,calibration):
    selected = max(max(r['params']['screen_feeds_ohm']) for r in cases)
    slow = calibration['selected']['threshold_A']
    high_scale = calibration['high_scale']
    rows = []
    for case in cases:
        p, trace = case['params'], case['trace']
        assert p['screen_feeds_ohm'] == [selected, selected]
        assert p['name'] == 'rated' and trace['steady_block_checked'] and len(trace['results']) == 6
        audio = trace['speaker']
        high_slow = high_scale * max(t['slow_high_peak_A'] for t in trace['results'])
        high_fast = high_scale * max(t['fast_high_peak_A'] for t in trace['results'])
        power_pass = abs(audio['power_W']-25.) <= .025 and audio['distortion_pct'] < 5.
        sensor_pass = high_slow < slow and high_fast < .450
        rows.append(dict(selector_V=p['selector_V'], line_fraction=p['line'],
                         mains_V=round(p['selector_V']*p['line']), Hz=trace['hz'], input_mVpk=p['drive_mVpk'],
                         power_W=audio['power_W'], distortion_pct=audio['distortion_pct'],
                         highest_calibrated_slow_A=high_slow, highest_calibrated_fast_A=high_fast,
                         slow_margin_A=slow-high_slow, fast_margin_A=.450-high_fast,
                         matched_clean_power=power_pass, rated_permitted=sensor_pass,
                         deck_sha256=case['deck_sha256']))
        if 'preload_ohm' in p:
            rows[-1]['preload_ohm']=p['preload_ohm']
    rows.sort(key=lambda r:(r['selector_V'],r['mains_V']))
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--restart',action='store_true',help='Check both ends of the new preload envelope')
    args=parser.parse_args()
    if args.restart:
        names=('preamp-winding-restart.json','winding-calibration.json','preamp-low-sense.json')
        runs,calibration,detector=[json.loads((SIM/n).read_text()) for n in names]
        rows=assess(runs['rows'],calibration)
        assert len(rows)==12
        for load in detector['audio_load_bounds_ohm']:
            assert [r['mains_V'] for r in rows if r['preload_ohm']==load]==[108,120,132,198,220,242]
    else:
        names = ('preamp-winding-rated.json', 'preamp-winding-mains.json', 'winding-calibration.json')
        low, mains, calibration = [json.loads((SIM/n).read_text()) for n in names]
        assert len(low['rows']) == 8 and len(mains['rows']) == 4
        selected = max(max(r['params']['screen_feeds_ohm']) for r in low['rows'])
        cases = [r for r in low['rows'] if r['params']['screen_feeds_ohm']==[selected,selected]]+mains['rows']
        rows=assess(cases,calibration)
        assert [r['mains_V'] for r in rows] == [108,120,132,198,220,242]
    result = dict(checkpoint='CB-354' if args.restart else 'CB-350', hardware_verified=False, rows=rows,
                  audio_passed=all(r['matched_clean_power'] for r in rows),
                  rated_permitted=all(r['rated_permitted'] for r in rows),
                  minimum_slow_margin_A=min(r['slow_margin_A'] for r in rows),
                  minimum_fast_margin_A=min(r['fast_margin_A'] for r in rows),
                  input_sha256={n:sha256((SIM/n).read_bytes()).hexdigest() for n in names},
                  scope='Same selected upper screen-resistor pair, six-valve 1 kHz/8-ohm load, '
                        '0.100-ohm CT shunt and two windowed winding-current detectors at both '
                        'nominal line voltages and their +/-10 percent limits. Apply the CB-349 '
                        'calibration bounds to all six sample-phase and heater-skew results. '
                        'The long-time steady playing block is included. Physical mains selection, '
                        'fuse clearances, calibration and transformer temperature remain open.')
    output='protected-mains-output.json'
    if args.restart:
        output='protected-restart-mains.json'
        result['scope']+=' Repeat all six mains points at both ends of the CB-352 installed load envelope.'
    (SIM/output).write_text(json.dumps(result, indent=1, allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
