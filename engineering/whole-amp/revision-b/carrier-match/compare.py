"""Build or verify the return-pair record offline. No SPICE, CAD or hardware access."""
import argparse
import json
from records import D, source
from pairing import audio, check_sign, peaks, ripple, swap
from pair_window import SETTINGS, candidate, neighborhood

OUT = D / 'evidence/pairing.json'


def review(job, refs, points):
    key, request, estimate = job
    original = request['legs']
    def score(parts):
        limits, results = audio(parts, refs)
        spectra = list(ripple(parts, refs, points))
        base = [s for s in spectra if s['dcr'] == 0]
        assert len(spectra) == 162 and len(base) == 54
        return dict(parts=parts, audio=limits, requested=results[request['anchor']],
                    max_sign_error=check_sign(parts, refs, points), equal_DCR=peaks(base),
                    all_DCR=peaks(spectra))
    given, exchanged = score(original), score(swap(original))
    if estimate:
        assert estimate['case'] == request['anchor']
        assert abs(estimate['margin_V']*1000 - given['requested']['margin_mV']) < 1.e-7
        assert abs(estimate['Vpk'] - given['requested']['Vpk']) < 1.e-10
    if request['family'] == 'aligned':
        assert given == exchanged and given['equal_DCR']['winding_mV'] == 0.
    return dict(id=key, source_case=request['anchor'], family=request['family'],
                individual=request['multiple'], average=request.get('average'),
                given=given, swapped=exchanged)


def derive():
    refs, points, jobs, provenance = source()
    assert [r['case'] for r, _ in refs[:2]] == ['1000-0.7-0-20000-2400','1000-0.7-1-20000-2400']
    assert len({tuple(r['limits_V']) for r, _ in refs}) == 1
    records = [review(j, refs, points) for j in jobs]
    by_id = {t['id']:t for t in records}
    for i in range(1,9):
        t = by_id[f'M{i:02}']
        assert (t['given']['all_DCR']['winding_mV'] > t['swapped']['all_DCR']['winding_mV']) == bool(i%2)
    assert by_id['P10']['given'] == by_id['M08']['given']
    assert by_id['M05']['given']['audio']['misses'] > 0
    assert by_id['M05']['swapped']['audio']['misses'] == 0
    choices = {k:candidate(k, parts, refs, points) for k, parts in SETTINGS.items()}
    assert choices['N']['equal_DCR']['winding_mV'] == 0
    assert choices['X2']['all_DCR']['winding_mV']['value'] < .2
    assert choices['X2']['uncrossed']['all_DCR']['winding_mV'] > 25
    by_sign = choices['X2']['by_DCR_winding_mV']
    assert by_sign['1'] < by_sign['0'] < by_sign['-1']
    return dict(hardware_verified=False, release=False, records=provenance, columns=[
        'positive uH', 'negative uH', 'positive nF', 'negative nF'],
        conditions=dict(drive='15 V, 50% equal-phase return carrier, 4 ns edges, odd orders 1 to 9',
        quantities='Carrier volts and amps are RMS unless marked. Audio is peak after 1 kHz gain adjustment.',
        DCR='0 uses both endpoint resistances. +1 puts the lower DCR at P. -1 puts it at N.',
        skew='0 uses both endpoint switch paths. +1 puts 90 mOhm at P, 135 at N. -1 reverses.',
        scope='DCR mismatch and switch skew apply to carrier only. Each maximum can be a different case.',
        audio_limits_Vpk=refs[0][0]['limits_V']), requests=records, choices=choices,
        neighborhood=neighborhood(refs, points))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument('--save', action='store_true')
    choice.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError('Checks require an unoptimized interpreter.')
    data = derive()
    output = json.dumps(data, indent=1, allow_nan=False, ensure_ascii=False)+'\n'
    if args.save:
        temp = OUT.with_suffix('.new')
        temp.write_text(output)
        assert json.loads(temp.read_text()) == data
        temp.replace(OUT)
    assert OUT.read_text() == output
    grid = data['neighborhood']
    print('Verified', len(data['requests']), 'requests and', len(data['choices']), 'trial sets.')
    print('Grid', grid['sets'], 'parts sets,', grid['audio']['points'], 'audio values,',
          grid['carrier_spectra'], 'RF spectra. Minimum predicted margin', grid['audio']['margin_V'], 'V.')


if __name__ == '__main__':
    main()
