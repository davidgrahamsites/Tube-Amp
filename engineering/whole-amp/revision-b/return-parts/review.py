"""Save the local T05 comparison or verify it offline. This study never changes an order or board."""
import json
from pathlib import Path
import sys
from inventory import D, catalog, carrier_checks, land_check, read, validated
from loss import compare, lower_trials


def result():
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    data, pilot, other, inputs = validated()
    return dict(inputs=inputs, interpreter="Python 3", scope="Four saved 20 kHz waveforms. Reprice only the two leg resistances. Keep all other terminal and stored powers and both currents fixed. Test the right channel idle load separately. Exclude a switched carrier, new trim, startup, a new thermal solution and delivered price.",
                hardware_verified=False, release=False, order=False, catalog=catalog(data),
                bootstrap=carrier_checks(data), land=land_check(data), exploratory=lower_trials(data), **compare(data,pilot,other))


def main():
    file = D/'evidence/comparison.json'
    rec = result()
    if sys.argv[1:]==["--check"]:
        assert read(file)==rec
    elif not sys.argv[1:]:
        file.write_text(json.dumps(rec, indent=1, allow_nan=False, ensure_ascii=False)+'\n')
    else:
        raise SystemExit("Use review.py or review.py --check.")
    print('review.py', sys.version.split()[0], len(rec['alternatives']), '10 uH chokes,', len(rec['exploratory']), 'other values,',
          len(rec['channel_checks']), 'waveforms,', len(rec['cap_leg']), 'leg limits,',
          sum(z['catalog_match'] for z in rec['catalog'].values()), 'China listings')
    print('Würth at 85 C',rec['alternatives']['7443251000'][1]['trials'][-1])


if __name__=='__main__':
    main()
