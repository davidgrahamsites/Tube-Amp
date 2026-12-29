"""Recheck review decisions, input hashes, task coverage, figures and local link targets."""
import argparse
from collections import Counter
import csv
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

from bs4 import BeautifulSoup

from native_checks import OUT, ROOT, WHOLE, identities

REPORT = OUT.parent / 'index.html'


def get(path):
    return json.loads(path.read_text())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def receipt(name):
    return get(OUT/(name+'.json'))


def cad(catalog):
    # Optional inventory includes historical revisions and symbols outside the two working sets.
    inventory = get(catalog)['files']
    sources = {item['path']:item['sha256'] for item in inventory
               if Path(item['path']).suffix.startswith('.kicad_') or
               Path(item['path']).name in ('sym-lib-table', 'fp-lib-table')}
    if not sources:
        raise ValueError('No KiCad files in supplied inventory')
    mismatches = [name for name, want in sources.items() if digest(ROOT/name) != want]
    assert not mismatches, mismatches
    return dict(as_of=get(catalog)['as_of'], count=len(sources), mismatches=mismatches,
                by_kind=dict(Counter(Path(i).suffix or Path(i).name for i in sources)),
                file_list_sha256=sha256(json.dumps(sources,sort_keys=True).encode()).hexdigest())


def check_native():
    rec = receipt('native')
    assert rec['sources_unchanged'] and identities() == rec['inputs']
    assert sum(item['renders'] for item in rec['schematics'].values()) == 54
    assert sum(item['severity'].get('error',0) for item in rec['schematics'].values()) == 2
    assert sum(item['unconnected_items']['total'] for item in rec['boards'].values()) == 171
    assert sum(item['schematic_parity']['total'] for item in rec['boards'].values()) == 319
    assert sum(item['paired'] for item in rec['boards'].values()) == 2
    bond = receipt('interfaces')['logical_bond']
    assert len(bond['checks']) == 8 and all(bond['checks'].values())
    assert (bond['endpoints'], bond['GND_endpoints'], bond['unmerged_groups']) == (621,121,140)
    parts = receipt('parts')
    assert parts['totals'] == dict(listed=200, holds=30, do_not_fit=19, mount=14, wire_land=62, reserved=1)
    assert len(parts['recorded_part_differences']) == 7 and len(parts['unrecorded_native_part']) == 51
    board = receipt('loops')['boards']
    assert parts['board_sha256'] == {k:v['sha256'] for k,v in board.items()}
    path, = [p for p in board['Reverb']['transfers'] if p['ports']=='JR2.2 C610.2 JR3.2 R607.2']
    assert abs(path['transfer_mohm']-53.93435)<.001 and path['reciprocity_error_ohm']<1e-8
    fit = receipt('fit')['holes']
    assert {k for k,v in fit.items() if v['below_radius']} == {'H1','H4','H5'}
    assert abs(fit['H6']['min_margin_mm'] + .775) < 1e-6
    panel = receipt('panel')
    assert panel['lengths_unset']==10 and abs(panel['closest_knob_gap_mm']-4.414)<.001
    assert (panel['cable_cases'],panel['cable_exceeded_1dB_full_band'],
            panel['cable_exceeded_1dB_10k_20k']) == (504,273,271)
    assert not panel['old_cavity_conflicts'] and panel['old_cavity_count']==30
    assert abs(panel['C2_short_new_start_peak']['V'] - 82.805)<.001
    return len(rec['inputs'])


def check_models():
    nominal = get(WHOLE/'simulation/mable-filter-trial.json')['rows']['one_stage']
    for name in ['transients','limits','loading','polarity','low-tone']:
        report = receipt(name)
        assert report['hardware_verified'] is False
        model = report.get('source', report.get('model'))
        assert model['nominal_deck_matches'] and model['nominal_deck_sha256'] == nominal['deck_sha256']
    assert receipt('return')['range_screen']['filter_endpoint_combinations']==256
    first = receipt('transients')['rows']
    second = receipt('limits')['rows']
    assert (len(first), len(second)) == (16,12)
    for row in first[:2]:
        tone = row['tone']
        ref, = [t for t in nominal['strong_1p35Vpk'] if t['Hz']==tone['hz']]
        assert abs(tone['JR1']['fundamental_Vpk']-ref['JR1']['fundamental_Vpk']) < .001
    assert [r['tone']['signed_margin_V']>0 for r in first[2:10]] == [False]*4+[True]*4
    assert [r['tone']['signed_margin_V']>0 for r in second[4:]] == [True,True,False,True,True,True,True,False]
    assert receipt('margin')['max_half_step_change_Vpk'] < .001
    low = receipt('low-tone')
    assert len(low['runs'])==2 and low['refinement_change_V']<.001
    for row in low['runs']:
        assert row['signed_margin_V']>0 and .659 < row['magnetizing_fundamental_Apk'] < .660
    assert len(receipt('loading')['cases'])==10
    polarity = receipt('polarity')['sign_control']
    assert len(polarity['rows'])==6 and max(polarity['max_relative_residual'].values()) < 1e-8
    amp = receipt('amplifier')
    assert [(amp['feedback'][k]['all']['count'],amp['feedback'][k]['all']['passed'])
            for k in ('native','trial')] == [(972,644),(972,690)]
    assert all(r['error_sum_W']<.025 for r in amp['rated']) and len(amp['rated'])==2
    assert amp['signals']['tests']==12 and len(amp['signals']['replays'])==8 and amp['signals']['exact_summary_match']
    systems = receipt('systems')
    assert systems['bank']['cases']==64
    assert len(systems['protection']['both_delayed'])==3
    assert all(14<c['first_over_limit_us']<16 for c in systems['protection']['both_delayed'])
    mains = receipt('mains')
    assert (mains['matched_normal_states'],mains['matched_injected_states'])==(2,42)
    return dict(strong_tones=len(first)+len(second)+len(low['runs']), feedback_cases=1944,
                saved_signal_checks=8, software_tests=12, contact_cases=44)


@lru_cache(maxsize=200)
def soup(path):
    return BeautifulSoup(path.read_text(), 'html.parser')


def check_report():
    doc = soup(REPORT)
    ids = [t['id'] for t in doc.select('[id]')]
    assert len(ids) == len(set(ids))
    tasks = [row.td.get_text(strip=True)[:3] for row in doc.select('.queue tbody tr')]
    assert tasks == [f'T{i:02}' for i in range(1,19)]
    with (ROOT/'Design Imperatives/review/prototype-checks.csv').open() as f:
        areas = [row['check_id'] for row in csv.DictReader(f)]
    assert len(areas)==20 and [i for i in ids if i.startswith('IMP-')] == areas
    inventory = get(ROOT/'Design Imperatives/review/inventory.json')
    for row in inventory['files']:
        assert digest(ROOT/'Design Imperatives'/row['file']) == row['sha256']
    assert sum(len(row['rules']) for row in inventory['files'])==364
    local = 0
    for tag in doc.select('[href], [src]'):
        link = tag.get('href',tag.get('src'))
        target = urlsplit(link)
        if target.scheme or target.netloc:
            continue
        dest = (REPORT.parent/unquote(target.path)).resolve() if target.path else REPORT
        assert dest.exists(), link
        if dest.suffix=='.html' and target.fragment:
            assert soup(dest).find(id=unquote(target.fragment)), link
        local += 1
    images = doc.select('figure img')
    assert len(images) == 6
    for img in images:
        assert img.get('alt', '').strip()
        ElementTree.parse(REPORT.parent/img['src'])
    return dict(tasks=len(tasks), imperative_areas=len(areas), rule_files=len(inventory['files']),
                local_references=local, linked_diagrams=len(images))

def source_files():
    """Locate non-CAD inputs in the same engineering modules as their factories."""
    from mechanical import INPUTS
    from mains import SOURCES
    from panel import FILES as panel_files
    from supplies_and_spring import FILES as system_files
    checked = set()
    for name, paths in [('amplifier',None), ('return',None), ('fit',INPUTS), ('mains',SOURCES),
                        ('systems',system_files), ('panel',panel_files), ('parts',None)]:
        evidence = receipt(name)
        mapping = evidence['inputs'] if name=='fit' else evidence['source_sha256']
        if paths is None:
            base = WHOLE.parent/'component-selection/current-build' if name=='parts' else WHOLE/'simulation'
            paths = [base/filename for filename in mapping]
        assert {p.name:digest(p) for p in paths} == mapping, name
        checked.update(paths)
    return len(checked)


def archive():
    course = ROOT/'sources/tube-fundamentals'
    manifest = get(course/'manifest.json')
    entries = manifest['recordings']
    assert all(digest(course/t['transcript'])==t['transcript_sha256'] for t in entries)
    return dict(transcripts=len(entries), unavailable_audio_paths=sum(
        not (Path(manifest['source_folder'])/t['file']).is_file() for t in entries))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, help='optional pre-check inventory from the project catalog')
    args = parser.parse_args()
    result = dict(report_sha256=digest(REPORT), current_native_sources=check_native(),
                  linked_source_files=source_files(), results=check_models(), coverage=check_report(),
                  historical_archive=archive(), hardware_verified=False)
    if args.inventory:
        result['catalog_comparison'] = cad(args.inventory)
    result['evidence_sha256'] = {p.name:digest(p) for p in sorted(OUT.iterdir())
                                 if p.suffix in ('.json','.svg') and p.name!='verified.json'}
    (OUT/'verified.json').write_text(json.dumps(result,indent=2)+'\n')
    print({k:v for k,v in result.items() if k!='evidence_sha256'})


if __name__=='__main__':
    main()
