"""Recheck the B1 extraction, source crosswalk and static power bounds."""
import csv
import json
import sys
from pathlib import Path
from board import read_board, REFS
from power import limits

HERE = Path(__file__).resolve().parent
WHOLE = HERE.parents[2]


def audit():
    with (HERE/'candidates.csv').open() as f:
        parts = {r['reference']:r for r in csv.DictReader(f)}
    assert tuple(parts) == REFS
    with (HERE.parent/'reserve/options.csv').open() as f:
        old = {r['reference']:r for r in csv.DictReader(f) if r['trial_ohm']==r['baseline_ohm']}
    assert [r['ohm'] for r in parts.values()] == ['5760','18200','20000']
    assert [r['lcsc'] for r in parts.values()] == ['C2083469','C4150551','C860216']
    for ref, row in parts.items():
        assert row['ohm'] == old[ref]['trial_ohm']
        assert row['tolerance_pct'] == '0.1' and row['tcr_ppm_C'] == '10'
        assert row['order_qty'] == '0' and int(row['catalog_mW']) >= 100
        if ref != 'R909':
            assert row['part'] == old[ref]['part'] and row['lcsc'] == old[ref]['china_catalog']
    assert old['R909']['listed_mW']=='62.5' and parts['R909']['part']=='RQ73C1J5K76BTD'
    travel = json.loads((WHOLE/'revision-b/evidence/wiper-range.json').read_text())
    assert travel['combined_fixed_tolerance']==0.0025 and travel['feedback_ohm']==38200
    boards = ['cad','mated-review','teardrop-review']
    files = [WHOLE/'revision-b-layout'/folder/'main/Main_B.kicad_pcb' for folder in boards]
    raw = [read_board(path, parts) for path in files]
    assert raw[0] == raw[1] == raw[2]
    results = limits(parts,raw[0]['pads'])
    assert results['resistors']['R909']['envelope_mW'] < 40
    assert results['resistors']['R911']['allowed_85C_mW'] < 83
    return dict(boards=boards, local_readback=raw[0], accepted_for_order=False,
                bench_verified=False, **results)


if __name__ == '__main__':
    assert __debug__ and sys.argv[1:] in (['--save'], ['--check'])
    report = json.dumps(audit(), indent=2, allow_nan=False) + '\n'
    out = HERE/'evidence/results.json'
    if sys.argv[1] == '--save':
        out.write_text(report)
    assert out.read_text()==report
    print('3 Main boards agree. 3 rating screens passed. Opposing rails on R909 excluded.')
