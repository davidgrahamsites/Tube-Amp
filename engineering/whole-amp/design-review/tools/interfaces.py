"""Recheck GB1 on a temporary copy and classify live KiCad diagnostics."""
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import sys

from native_checks import WHOLE, CIRCUIT, CLI, OUT, identities
sys.path.insert(0,str(CIRCUIT.parent/'tools'))
import check_grounding as bond


def verify_bond():
    # Share only inputs. All outputs and the negative control stay in scratch space.
    with TemporaryDirectory(prefix='renegade-bond-review-') as path:
        root=Path(path)/'whole-amp'/'reverb-600'
        (root/'review').mkdir(parents=True)
        for name in ('circuit.json','grounding-contract.json'):
            (root/name).symlink_to(CIRCUIT.parent/name)
        (root.parent/'pcb-measured-r').symlink_to(WHOLE/'pcb-measured-r',target_is_directory=True)
        bond.ROOT=root
        bond.CLI=CLI
        with redirect_stdout(StringIO()):
            bond.main()
        receipt=json.loads((root/'review'/'grounding-audit.json').read_text())
    components=json.loads((CIRCUIT.parent/'circuit.json').read_text())['components']
    nets=Counter(n for c in components if not c['reference'].startswith('#')
                 for n in c['pins'].values() if n is not None)
    return dict(checks=receipt['checks'],source={k:receipt[k] for k in ('circuit_sha256','contract_sha256')},
                endpoints=sum(nets.values()),unmerged_groups=len(nets),
                PE=receipt['safety_earth_endpoints'],GND_endpoints=nets['GND'],
                scope='600R-1 only. Removed GB1 from a temporary drawing for the negative control. No physical isolation or safety test.')


def classify(folder):
    before=identities()
    assert before == json.loads((OUT/'native.json').read_text())['inputs']
    result={'logical_bond':verify_bond(),'erc':{},'parity':{}}
    for p in sorted(folder.glob('*-erc.json')):
        result['erc'][p.stem[:-4]]=[dict(sheet=s['path'],severity=v['severity'],kind=v['type'],
               issue=v['description'],items=[x['description'] for x in v['items']])
               for s in json.loads(p.read_text())['sheets'] for v in s['violations']]
    for p in sorted(folder.glob('*-drc.json')):
        rows=json.loads(p.read_text())['schematic_parity']
        result['parity'][p.stem[:-4]]=[dict(kind=v['type'],issue=v['description'],
              items=[x['description'] for x in v['items']]) for v in rows
              if v['type'] in ('net_conflict','duplicate_footprint','extra_footprint','missing_footprint')]
    assert len(result['erc'])==3 and len(result['parity'])==3
    assert identities()==before
    print(result['logical_bond'])
    print({k:Counter(i['kind'] for i in v) for k,v in result['parity'].items()})
    (OUT/'interfaces.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scratch',type=Path)
    classify(parser.parse_args().scratch)
