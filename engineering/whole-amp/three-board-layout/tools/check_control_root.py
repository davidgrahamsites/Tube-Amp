"""Check the editable Power and Control root against native board pins and symbol identities."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import pcbnew
from check_power_capture import CLI, MODULE

STEM = 'Renegade_PowerControl'
EXPECTED = set("""
C202 C209 C210 C211 C351 C352 C353 D205 D207 JC002 JC010 R801 R802
C12 C13 C25 C26 C29 C30 D3 D4 D5 D6 R17 R35 R501 R502 C505 R506 R507 R508 R509
JP003 JP004 JP005 JP006 JP007 JP008 JP009 JP010 JP011 JP012
C203 C204 C205 C206 C207 R803 R804 U5 R215 D206 D209 C212 C213 C214 C301 C311 C321 D201 D202 D203 D204 D208 D301 D302 D311 D312
D333 D342 JC001 JC003 JC006 JC007 JC011 JC021 JC022 JC023 JC024 JC025 JC026 Q1 Q2
R301 R302 R303 R304 R311 R312 R313 R314 JP001 JP002 R40 D7 C28 R39 C27 R38 RV10 R503
R805 R806 R807 R808 R809 R810 R811 R812 C805 C806 U801 U802
R321 R322 R331 R332 R341 R342 U1 U2 U3 U7
""".split())


def groups(membership):
    grouped = defaultdict(set)
    for pin, net in membership.items():
        grouped[net].add(pin)
    return {frozenset(pins): name for name, pins in grouped.items()}


def verify(schematic_dir=MODULE/'boards', *, require_clean_erc=True, report_missing_links=False):
    root = schematic_dir / (STEM+'.kicad_sch')
    pcb = schematic_dir / (STEM+'.kicad_pcb')
    board = pcbnew.LoadBoard(str(pcb))
    footprints = {fp.GetReference(): fp for fp in board.GetFootprints()}
    with TemporaryDirectory() as directory:
        netlist = Path(directory)/'root.xml'
        erc = Path(directory)/'erc.json'
        subprocess.run([CLI,'sch','export','netlist','--format','kicadxml','-o',str(netlist),str(root)],check=True,stdout=subprocess.DEVNULL)
        subprocess.run([CLI,'sch','erc','--severity-all','--format','json','-o',str(erc),str(root)],check=True,stdout=subprocess.DEVNULL)
        data = ET.parse(netlist)
        checks = json.loads(erc.read_text())
    components = data.findall('./components/comp')
    refs = [c.get('ref') for c in components]
    assert set(refs) == EXPECTED and len(refs) == len(EXPECTED), 'root part set'
    pins = {}
    identities = {}
    missing_links = {}
    for c in components:
        ref = c.get('ref')
        fp = footprints[ref]
        if ref == 'D209':
            assert c.find("property[@name='dnp']") is not None and fp.GetAttributes() & pcbnew.FP_DNP
        assert (fp.GetValue(),fp.GetFPIDAsString()) == (c.findtext('value'),c.findtext('footprint')), ref
        units = sorted(c.findtext('tstamps').split())
        path = fp.GetPath().AsString()
        schematic_paths = [c.find('sheetpath').get('tstamps') + u for u in units]
        if report_missing_links and ref in ('R801','R802') and not path:
            missing_links[ref] = schematic_paths
        else:
            assert path in schematic_paths, f'{ref}: PCB symbol path {path!r} does not match {schematic_paths}'
        fields = {f.get('name'): f.text for f in c.findall('./fields/field')}
        board_fields = {f.GetName(): f.GetText() for f in fp.GetFields()}
        mpn = board_fields.get('Selected_MPN', '')
        assert not mpn or fields.get('Selected_MPN') == mpn, ref
        identities[ref] = dict(units=units, footprint=fp.GetFPIDAsString(), value=fp.GetValue(),
                               symbol_path=path, sheet=c.find('sheetpath').get('names'), board_mpn=mpn, schematic_mpn=fields.get('Selected_MPN', ''))
        for pad in fp.Pads():
            if pad.GetNumber():
                pin = f'{ref}.{pad.GetNumber()}'
                assert pin not in pins or pins[pin] == pad.GetNetname()
                pins[pin] = str(pad.GetNetname())
    drawn = {}
    for net in data.findall('./nets/net'):
        for n in net.findall('node'):
            pin = n.get('ref')+'.'+n.get('pin')
            assert pin not in drawn
            drawn[pin] = net.get('name')
    assert pins.keys() == drawn.keys(), 'numbered pin set'
    physical, schematic = groups(pins), groups(drawn)
    assert physical.keys() == schematic.keys(), 'pin membership differs'
    assert pins == drawn, 'fully qualified schematic and board net names differ'
    violations = [v for sheet in checks['sheets'] for v in sheet['violations']]
    if require_clean_erc:
        assert not violations, [(v['type'], v['severity']) for v in violations]
    all_pins = {f'{ref}.{pad.GetNumber()}':str(pad.GetNetname())
                for ref,fp in footprints.items() for pad in fp.Pads() if pad.GetNumber()}
    by_name = {n:g for g,n in groups(all_pins).items()}
    partial = {n:sorted(by_name[n]-g) for g,n in physical.items() if g != by_name[n]}
    sheet_files = {c.find('sheetpath').get('names') for c in components}
    return dict(root_sha256=sha256(root.read_bytes()).hexdigest(),board_sha256=sha256(pcb.read_bytes()).hexdigest(),
                component_count=len(components),board_footprints=len(footprints),unrepresented_refs=sorted(footprints.keys()-set(refs)),
                represented_pins=len(pins),represented_nets=len(physical),board_named_pins=len(all_pins),
                board_nets=len(by_name),unrepresented_nets=sorted(by_name.keys()-set(pins.values())),
                partially_drawn_nets=partial,represented_sheets=sorted(sheet_files),
                components=identities,native_nets=dict(sorted(pins.items())),ordinary_erc_findings=len(violations),
                ordinary_erc_pass=not violations, erc_details=violations,
                missing_symbol_links=missing_links,
                all_numbered_board_pins_drawn=(pins == all_pins),
                fully_schematized=False,hardware_verified=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report-open-erc", action="store_true",
                        help="Record outstanding ERC findings alongside verified board pin mappings.")
    parser.add_argument("--report-missing-links", action="store_true",
                        help="List the two known pathless feed resistors while checking all their physical pins.")
    args = parser.parse_args()
    result = verify(require_clean_erc=not args.report_open_erc, report_missing_links=args.report_missing_links)
    (MODULE/'review/power-control-root.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['component_count'], 'components;', result['represented_pins'], 'numbered pins;', result['represented_nets'], 'nets;', result['ordinary_erc_findings'], 'ERC findings')
