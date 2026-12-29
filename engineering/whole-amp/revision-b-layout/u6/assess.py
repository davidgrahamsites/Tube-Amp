"""Rebuild or verify the U6 screen. Never run the upstream simulations."""
import argparse
import csv
from hashlib import sha256
import io
import json
from capture import HERE, load
from cases import evaluate
from direct import replay

OUTPUT = HERE / 'evidence'
FIELDS = (
    'index', 'mode', 'line_V', 'extra_A', 'IP_A', 'IN_A', 'U6_out_A', 'U6_in_A',
    'pmin_V', 'pmax_V', 'nmin_V', 'nmax_V', 'U4_in_V', 'U5_in_V', 'U6_margin_V', 'rms_A',
    'U6_W', 'U7_W', 'target_U6_C', 'target_peak_C', 'shielded_U6_C', 'shielded_peak_C',
    'target_lumped_C', 'shielded_lumped_C', 'raw_trace_V', 'output_drop_V', 'J1102_W',
    'output_trace_W', 'raw_trace_W', 'JC021_dc_W',
)


def outputs():
    data, hashes = load()
    report, rows = evaluate(data)
    report['direct'] = replay(data, rows)
    report['sha256_from_whole_amp'] = hashes
    table = io.StringIO(newline='')
    writer = csv.writer(table, lineterminator='\n')
    writer.writerow(FIELDS)
    for row in rows:
        writer.writerow(format(row[k], '.11g') if isinstance(row[k], float) else row[k] for k in FIELDS)
    blob = table.getvalue().encode()
    report['cases_csv_sha256'] = sha256(blob).hexdigest()
    text = json.dumps(report, allow_nan=False, indent=1, sort_keys=True) + '\n'
    return {'current.json': text.encode(), 'rows.csv': blob}


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true', help='Compare both artifacts without writing.')
    args = parser.parse_args()
    for name, content in outputs().items():
        path = OUTPUT / name
        if args.verify:
            if path.read_bytes() != content:
                raise SystemExit(f'Outdated U6 evidence in {path}')
        else:
            path.write_bytes(content)
        print('assess.py', 'verified' if args.verify else 'wrote', name, sha256(content).hexdigest())


if __name__ == '__main__':
    run()
