"""Reconcile the stand-alone shunt screen with the saved winding records."""
import argparse
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import sys

import drift


HERE = Path(__file__).resolve().parent
REV = HERE.parent
ROOT = REV.parents[2]
SOURCE = REV / 'evidence'
RESULT = HERE / 'evidence' / 'limits.json'
sys.path.insert(0, str(REV/'power'))
import shunt_limits as model


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check_catalog(parts):
    receipt = read(HERE/'evidence/mainland.json')
    assert not any(receipt[key] for key in ('order', 'quote', 'one_piece_price_confirmed',
                                             'Shanghai_confirmed', 'payment_confirmed'))
    offers = {o['product']['productModel']:o for o in receipt['offers']}
    for o in offers.values():
        assert len(o['sha256']) == 64 and o['url'].startswith('https://item.szlcsc.com/')
        assert o['total'] == o['Guangdong']+o['Jiangsu']
    for item in parts['parts']:
        offer = offers[item['mpn']]
        p = offer['product']
        assert offer['maker_sheet'] == parts['sheet'] and p['productCode'] == item['stock_code']
        assert p['productGradePlateName'].startswith(parts['maker'])
        assert p['productUnit'] == '个' and p['productUnsealVendition'] == 'yes'
        assert p['minBuyNumber'] == p['theRatio'] == p['convesionRatio'] == 1
        assert offer['Guangdong'] > 0 and p['hasStockNow'] == 'yes'
        assert isclose(p['encaptionPrice']/p['productMinEncapsulationNumber'], offer['page_price_CNY'])
    assert offers['Y44870R10000B9W']['total'] == 0


def upstream(parts, window):
    cfg = parts['screen']
    inputs = [HERE/'drift.py', HERE/'review.py', HERE/'ratings.json', HERE/'evidence/mainland.json',
              model.ADC, model.BASE, REV.parent/'tools/check_loaded_trip_response.py',
              REV.parent/'tools/check_winding_sensor_margin.py',
              REV/'power/shunt_limits.py', REV/'power/shunt_choice.py',
              REV/'power/winding_budget.py']
    assert Path(model.__file__).resolve() == REV/'power/shunt_limits.py'
    adc = read(model.ADC)
    assert adc['input_gain'] == cfg['raw_adc_gain'] == 4
    assert adc['shunt_ohm'] == parts['ohm'] == .100
    assert model.FIXED == cfg['electronics'] and cfg['offset_V'] == window['offset_V']
    assert (window['limits_A']['fast_peak_A'], window['limits_A']['slow_first_A'],
            window['limits_A']['slow_second_A']) == (model.FAST, model.SLOW, model.SLOW)
    assert window['initial_extra_A'] == .0005 and window['limits_A']['open_A'] == .264
    assert window['limits_A']['before_second_A'] == .264
    assert not (window['hardware_verified'] or window['release'] or window['operation_authorized'])
    assert isclose(window['half_count_V'],cfg['full_scale_V']/(2*(2**23-1)))
    traces = {}
    peaks = {}
    for key in ('220-512', '242-128'):
        path = SOURCE/f'shunt-margin-{key}.json'
        d = read(path)
        assert not (d['hardware_verified'] or d['release'])
        assert d['high_opening_A'] == window['initial_extra_A'] and d['shunt_ohms'] == parts['ohm']
        for ref in inputs:
            if ref.name in d['inputs']:
                assert d['inputs'][ref.name] == digest(ref), ref.name
        assert d['gain_bound']['status'] == 'bracketed'
        for interval in d['shunt_intervals'].values():
            assert isclose(interval['W'],interval['rms_A']**2*parts['ohm'])
        traces[key] = d
        peaks[key] = max(v['peak_A'] for v in d['shunt_intervals'].values())
        inputs.append(path)
    record = max(adc['rows'], key=lambda row:row['trace']['ct_worst_input_peak_V'])
    # Undo both CB-319 indication allowances before applying the candidate factors.
    old = record['trace']['ct_worst_input_peak_V']
    g, d = adc['acceptance_gain_error'], adc['acceptance_offset_V']
    peak = (old - d) / (1+g) / parts['ohm']
    assert isclose(peak*parts['ohm']*(1+g)+d,old)
    peaks['CB319_'+record['case']] = peak
    return traces, peaks, {str(p.relative_to(ROOT)):digest(p) for p in inputs}


def compare_window(records, window):
    """Read the owner comparison without regenerating waveform or detector data."""
    labels = {'fit':'RESI_trim', 'raw':'RESI_raw', 'solder':'RESI_solder'}
    options = {o['label']:o for o in window['options']}
    limits = window['longest']
    assert limits['spacing_ms'] == 4000 and limits['limit'] == 'before_second_A'
    repeats = [run for run in window['runs'] if run['period_ms'] == limits['spacing_ms']]
    assert {run['line_V'] for run in repeats} == {132, 220, 242}
    for mode, label in labels.items():
        row = options[label]
        case = records[mode]
        assert row['part'] == case['mpn']
        assert all(isclose(row['allowances'][k],v,rel_tol=1e-13) for k,v in case['allowances'].items())
        assert isclose(row['gain'],case['gain'],rel_tol=1e-13)
        assert all(isclose(a,b,rel_tol=1e-13) for a,b in zip(row['factor'],case['factor'],strict=True))
        check = model.verify_bounds(case['gain'], window['offset_V'], model.curve())
        assert check['prior_model_only'] and row['prior'] == check
        for run in repeats:
            assert run['comparison'][label]['comparison'] == 'bounded_below'
        case['reserve_A_at_4s'] = {str(run['line_V']):min(x['reserve_A'] for x in
                                    run['comparison'][label]['bounds'].values()) for run in repeats}
        assert min(case['reserve_A_at_4s'].values()) > 0


def evaluate():
    parts = read(HERE/'ratings.json')
    check_catalog(parts)
    window = read(SOURCE/'shunt-window.json')
    traces, peaks, sources = upstream(parts, window)
    ceiling = window['longest']['equality_gain']
    rows, stress = {}, {}
    for item in parts['parts']:
        for ppm in (parts['performance_table_ppm_K'], parts['N_ppm_K']):
            key = f"{item['mpn']}_{ppm}"
            rows[key] = {}
            for mode in ('fit','raw','solder'):
                case = drift.gain_case(parts, item, mode, ppm, ceiling)
                case['gain_below_400ms_bracket'] = {}
                for k, data in traces.items():
                    bracket = data['gain_bound']
                    assert not bracket['lower'] <= case['gain'] <= bracket['upper']
                    case['gain_below_400ms_bracket'][k] = case['gain'] < bracket['lower']
                rows[key][mode] = case
            stress[key] = drift.physical(parts, item, ppm, window['half_count_V'], peaks)
    primary = 'PCSR2512BR100N6_15'
    compare_window(rows[primary], window)
    heat = {k:drift.interval_heat(d['shunt_intervals'], stress[primary]['resistance_ohm'][1])
            for k,d in traces.items()}
    return dict(inputs=sources, selected_for_comparison=primary,
                owner_summary=window['longest'], gain=rows, stress=stress, heat=heat,
                hardware_verified=False, release=False, order=False,
                constraints='Four separate lands. No demonstrated contact bound, open-sense integrity or fit. No new waveform.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    record = evaluate()
    if args.check:
        assert record == read(RESULT), 'Update only after reviewing the changed inputs.'
    else:
        RESULT.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')
    print('review.py', len(record['gain'])*3, 'gain cases,', len(record['stress']),
          'stress cases, two current records, three opening comparisons. Hardware on hold.')
