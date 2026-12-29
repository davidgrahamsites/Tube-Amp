"""Record the dated review and verify original CAD without invoking any editor."""
from hashlib import sha256
from pathlib import Path
from collections import Counter
import json
import sys

REV = Path(__file__).resolve().parents[1]
ROOT = REV.parents[2]
TARGET = REV / 'evidence/baseline.json'
REVIEW = REV.parent / 'design-review'
TYPES = ('.kicad_sch','.kicad_pcb','.kicad_dru','.kicad_sym','.kicad_mod','.kicad_pro','.kicad_prl',
         'sym-lib-table','fp-lib-table')


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def capture(path):
    inventory = json.loads(path.read_text())
    files = {f['path']: f['sha256'] for f in inventory['files'] if f['path'].endswith(TYPES)}
    counts = Counter(Path(f).suffix or Path(f).name for f in files)
    old = json.loads((REVIEW/'evidence/verified.json').read_text())
    assert counts == old['catalog_comparison']['by_kind']
    assert digest(REVIEW/'index.html') == old['report_sha256']
    assert not TARGET.exists()
    payload = dict(scope='Electric Renegade before FB-363. Three frozen PCB drafts and historical CAD.',
                   review_sha256=old['report_sha256'], counts=dict(counts), files=files)
    with TARGET.open('x') as f:
        f.write(json.dumps(payload, indent=2, ensure_ascii=False)+'\n')


def verify():
    baseline = json.loads(TARGET.read_text())
    assert digest(REVIEW/'index.html') == baseline['review_sha256']
    for path, expected in baseline['files'].items():
        assert digest(ROOT/path) == expected, path
    new_boards = [p for p in ROOT.rglob('*.kicad_pcb') if
                  not any(s.startswith('.') for s in p.relative_to(ROOT).parts)
                  and str(p.relative_to(ROOT)) not in baseline['files']]
    # FB-384 permits these three new, paired design files only. No old hash changes.
    designs = REV.parent / 'revision-b-layout' / 'cad'
    permitted = {designs / folder / (stem + '.kicad_pcb') for folder,stem in
                 (('main','Main_B'),('power','PowerControl_B'),('reverb','Reverb_B'))}
    unexpected = set(new_boards) - permitted
    assert not unexpected, sorted(unexpected)
    for board in new_boards:
        assert not board.is_symlink() and board.with_suffix('.kicad_sch').is_file(), board
    print('Separate B1 boards',len(new_boards),'of 3. Verify completeness with the B1 comparison.')
    print('Verified',len(baseline['files']),'original CAD files, including',baseline['counts']['.kicad_pcb'],'boards.')


if __name__ == '__main__':
    if len(sys.argv)>1:
        capture(Path(sys.argv[1]))
    verify()
