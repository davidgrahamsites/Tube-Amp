"""Bind the named Reverb board to a fresh KiCad XML export and its harness."""
from pathlib import Path
from xml.etree import ElementTree as ET
from hashlib import sha256
from tempfile import TemporaryDirectory
import csv
import json
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REV = HERE.parent
ROOT = REV.parents[2]
LAYOUT = REV.parent / 'revision-b-layout'
PROJECT = LAYOUT / 'plug-review'
POSITION = LAYOUT / 'evidence/b1-positions.csv'
RECEIPT = LAYOUT / 'reverb-entry/evidence/project.json'
OFFER = REV.parents[1] / 'component-selection/current-build/r605-offer.json'
CLI = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
sys.path[:0] = [str(REV / 'control'), str(REV / 'harness')]
import contacts
import pot_ends
import selector

def read(path):
    return json.loads(path.read_bytes())

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def inputs():
    paths = [RECEIPT, POSITION, OFFER, REV.parent/'expression-control/results/pedal-port-validation.json',
             REV.parent/'expression-control/tools/check_pedal_port.py', REV/'control/pedal.py',
             REV/'control/selector.py', REV/'harness/contacts.py', REV/'harness/pot_ends.py']
    paths += [REV/'evidence'/name for name in ('reverb-packages.json', 'tank.json',
                                              'wet-verified.json','pedal.json','selector.json')]
    paths += sorted(HERE.glob('*.py'))
    return {str(p.relative_to(ROOT)): digest(p) for p in paths}

def export():
    record = read(RECEIPT)
    assert not record['release'] and not record['hardware_verified'] and len(record['candidate']) == 20
    with TemporaryDirectory(prefix='reverb-desk-') as temp:
        for name, key in record['candidate'].items():
            origin = PROJECT / name
            assert digest(origin) == key and not origin.is_symlink()
            assert digest(LAYOUT / "mated-review" / name) == key, name
            dest = Path(temp) / name
            dest.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(origin, dest)
        subprocess.run([CLI,'sch','export','netlist','--format','kicadxml',
                        '-o','read.xml','reverb/Reverb_B.kicad_sch'],cwd=temp,check=True)
        root = ET.parse(Path(temp)/'read.xml')
        pcb = (Path(temp)/'reverb/Reverb_B.kicad_pcb').read_text()
    assert sha256(pcb.encode()).hexdigest() == record['readback']['board_hash']
    return root, pcb

def native(root, pcb):
    """Read numbered pads in the registered KiCad 10 text format. Reject unknown forms."""
    parts = {c.get('ref'): dict(value=c.findtext('value'), package=c.findtext('footprint'),pins={})
             for c in root.findall('components/comp')}
    nets = root.findall('nets/net')
    for n in nets:
        key = n.get('name')
        for node in n.findall('node'):
            pins = parts[node.get('ref')]['pins']
            assert node.get('pin') not in pins
            pins[node.get('pin')] = '' if key.startswith('unconnected-') else key
    original = read(REV/'evidence/reverb-packages.json')['parts']
    assert len(parts) == len(original) == 94 and len(nets) == 65
    for old in original:
        item = parts[old['ref']]
        assert item['pins'] == old['pins'], (old['ref'],item['pins'],old['pins'])
        assert item['value'] == old['value'], (old['ref'],item['value'],old['value'])
    assert sum(len(v['pins']) for v in parts.values()) == 245
    positions = {}
    for name, body in re.findall(r'^\t\(footprint "([^"]+)"\n(.*?)^\t\)$',pcb,re.M|re.S):
        ref = re.search(r'\(property "Reference" "([^"]+)"',body)[1]
        val = re.search(r'\(property "Value" "([^"]+)"',body)[1]
        assert ref not in positions and name == parts[ref]['package'] and val == parts[ref]['value'], ref
        pins = {}
        for num, pad in re.findall(r'^\t\t\(pad "([^"]+)".*?\n(.*?)^\t\t\)$',body,re.M|re.S):
            label = re.search(r'\(net "([^"]+)"',pad)
            assert label, (ref,num)
            k = label[1]
            pins[num] = '' if k.startswith('unconnected-') else k
        assert pins == parts[ref]['pins'], (ref,pins,parts[ref]['pins'])
        positions[ref] = body
    assert set(positions) == set(parts)
    return parts, positions

def check_ports(parts):
    headers = {r:v for r,v in contacts.PORTS.items() if r.startswith('JR')}
    assert set(headers) == {r for r in parts if r.startswith('JR')}
    for r, (nets, _, _) in headers.items():
        assert parts[r]['pins'] == {str(i):n if n!='-' else '' for i,n in enumerate(nets.split(),1)},r
    assert pot_ends.PANEL == ['CTRL_RETURN','PANEL_WIPER','VREF5']
    assert pot_ends.LUGS['RV602'] == (1,2,3)
    assert not {'RV602','R609','JR4'} & parts.keys()
    return {r:v[0] for r,v in headers.items()}

def inspect():
    root, pcb = export()
    parts, positions = native(root,pcb)
    with POSITION.open(encoding='utf-8-sig') as f:
        bom = {r['ref']:r for r in csv.DictReader(f) if r['board']=='reverb'}
    assert set(bom) == set(parts)
    assert all(r['package']==parts[k]['package'] and r['value']==parts[k]['value'] for k,r in bom.items())
    summary = dict(kicad=subprocess.check_output([CLI,'version'],text=True).strip(),
                   files=20,matched_fitted_files=20,board_sha256=sha256(pcb.encode()).hexdigest(),parts=94,pins=245,
                   exported_nets=65,ports=check_ports(parts),pending_controller=True)
    return summary,parts,positions['R605'],bom['R605']
