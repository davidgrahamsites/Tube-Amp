"""Check spacing inside each unplaced Main footprint using its real schematic nets and KiCad rules."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

import pcbnew as k
from check_layout import BOARDS, CLI, MODULE
from relay_channels import LIBRARY


def check(directory):
    original = BOARDS / 'Renegade_Main.kicad_pcb'
    project = directory / original.name
    for ext in ('.kicad_pro', '.kicad_dru'):
        shutil.copyfile(original.with_suffix(ext), project.with_suffix(ext))
    xml = directory/'main.xml'
    subprocess.run([CLI, 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', str(xml),
                    str(original.with_suffix('.kicad_sch'))], check=True, stdout=subprocess.DEVNULL)
    source = ET.parse(xml)
    pins = {(p.get('ref'), p.get('pin')):n.get('name') for n in source.findall('.//nets/net')
            for p in n.findall('node')}
    main_board = k.LoadBoard(str(original))
    placed = {fp.GetReference() for fp in main_board.GetFootprints()}
    pending = {c.get('ref'):c.findtext('footprint') for c in source.findall('.//components/comp')
               if c.get('ref') not in placed and c.find("property[@name='exclude_from_board']") is None}
    libraries = {name:Path(uri.replace('${KIPRJMOD}',str(BOARDS))) for name,uri in
                 re.findall(r'\(name "([^"]+)"\).*?\(uri "([^"]+)"\)', (BOARDS/'fp-lib-table').read_text())}
    # Resolve project libraries from the isolated trial project.
    table = (BOARDS/'fp-lib-table').read_text().replace('${KIPRJMOD}', str(BOARDS))
    (directory/'fp-lib-table').write_text(table)
    assigned = sorted(ref for ref in pending if pending[ref])
    checks = {}
    for ref in assigned:
        findings = footprint_check(project, libraries, ref, pending[ref], pins)
        checks[ref] = dict(footprint=pending[ref],findings=findings)
    previous = footprint_check(project,libraries,'R922','Resistor_SMD:R_2512_6332Metric',pins)
    assert any('4.7000 mm' in f['rule'] and 'PA rail' in f['rule'] for f in previous), previous
    trials={}
    for ref,mpn in [('C928','C321C121FCG5TA'),('C929','C321C681FCG5TA')]:
        package='Renegade_Trial:KEMET_GoldMax_C321_P6.35'
        findings=footprint_check(project,libraries,ref,package,pins)
        assert not findings, (ref, findings)
        trials[ref]=dict(mpn=mpn,footprint=package,pitch_mm=6.35,land_gap_mm=4.25,
                         nominal_drill_mm=1.5,max_lead_diameter_mm=0.61,findings=findings,
                         assignment='candidate only',source='https://www.yageogroup.com/component-documentation/download/specsheet/'+mpn)
    mica = {}
    old_smd = {}
    for ref, name in [('C928', 'CDE_CD15_P5.944_Slotted'), ('C929', 'CDE_CD19_P8.74')]:
        assert {pins[(ref, pin)] for pin in ('1','2')} == {'PA_RETURN_TO_MIX','GND'}
        footprint = 'Renegade_Trial:' + name
        assert pending[ref] == footprint
        previous_smd = 'Capacitor_SMD:C_1206_3216Metric'
        old_smd[ref] = footprint_check(project, libraries, ref, previous_smd, pins)
        assert any(v['type']=='clearance' and '1.8000 mm' in v['rule'] for v in old_smd[ref])
        footprint_check(project, libraries, ref, footprint, pins)
        violations = json.loads(project.with_suffix('.json').read_text())['violations']
        assert not violations, (ref, violations)
        mica[ref] = dict(footprint=footprint, violations=violations)
    missing_slot = footprint_check(project, libraries, 'C928', mica['C928']['footprint'],
                                   pins, remove_slot=True)
    assert any(v['type']=='creepage' and '3.6440 mm' in v['rule'] for v in missing_slot)
    mica['C928']['removed_slot_findings'] = missing_slot
    bank = {}
    for name, px, py, gap in [('Vishay_WSL2512_7m_to_500m',1.65,3.68,4.06),
                              ('Vishay_CRCW1206_HP_Reflow',1.05,1.80,1.50)]:
        fp = k.FootprintLoad(str(libraries['Renegade_Trial']),name)
        a,b = (fp.FindPadByNumber(str(n)) for n in (1,2))
        assert a.GetSize() == b.GetSize()
        assert a.GetSize().x == round(px*1e6) and a.GetSize().y == round(py*1e6)
        assert b.GetPosition().x-a.GetPosition().x-a.GetSize().x == round(gap*1e6)
        # Both terminals are inside the same low-differential-voltage floating bank.
        footprint_check(project,libraries,'R1','Renegade_Trial:'+name,
                        {('R1','1'):'BANK_BUS',('R1','2'):'CAP_TERMINAL'})
        violations = json.loads(project.with_suffix('.json').read_text())['violations']
        assert not violations, (name,violations)
        bank[name] = dict(pad_mm=[px,py],gap_mm=gap,violations=violations)
    return dict(reinstated_mixer_1206_findings=old_smd,bank_resistor_trials=bank,mica_trials=mica,radial_capacitor_trials=trials,reinstated_R922_2512_findings=previous,checkpoint='CB-170',checked=checks,unassigned=sorted(set(pending)-set(assigned)),
                boundary='Isolated front-side footprints with schematic pad nets. No traces, parts in proximity, lead dressing, fitted bodies, or external wiring. No fabrication release.')


def footprint_check(project, libraries, ref, footprint, pins, *, remove_slot=False):
    # One board per part. KiCad can merge same-net-pair creepage findings on a shared panel.
    board = k.BOARD()
    nets = {}
    library, name = footprint.split(':',1)
    fp = k.FootprintLoad(str(libraries.get(library, LIBRARY/(library+'.pretty'))),name)
    assert fp, (ref, footprint)
    fp.SetReference(ref)
    fp.SetFPID(k.LIB_ID(library,name))
    fp.SetPosition(k.VECTOR2I(k.FromMM(65),k.FromMM(65)))
    if remove_slot:
        edges = [item for item in fp.GraphicalItems() if item.GetLayer() == k.Edge_Cuts]
        assert len(edges) == 4
        for edge in edges:
            fp.Remove(edge)
    board.Add(fp)
    numbered = {p.GetNumber() for p in fp.Pads() if p.GetNumber()}
    assert {pin for r,pin in pins if r==ref} <= numbered, ref
    for p in fp.Pads():
        net = pins.get((ref,p.GetNumber()))
        if net is None:
            continue
        if net not in nets:
            nets[net] = k.NETINFO_ITEM(board,net)
            board.Add(nets[net])
        p.SetNet(nets[net])
    x = y = 130
    corners = [(0,0),(x,0),(x,y),(0,y),(0,0)]
    for a,b in zip(corners,corners[1:]):
        line=k.PCB_SHAPE(board)
        line.SetShape(k.SHAPE_T_SEGMENT)
        line.SetLayer(k.Edge_Cuts)
        line.SetStart(k.VECTOR2I(*[k.FromMM(v) for v in a]))
        line.SetEnd(k.VECTOR2I(*[k.FromMM(v) for v in b]))
        board.Add(line)
    k.SaveBoard(str(project),board)
    output = project.with_suffix('.json')
    subprocess.run([CLI,'pcb','drc','--format','json','--severity-all','--all-track-errors','-o',
                    str(output),str(project)],check=True, stdout=subprocess.DEVNULL)
    findings = []
    for violation in json.loads(output.read_text())['violations']:
        if violation['type'] in ('clearance','creepage','shorting_items'):
            items = [item['description'] for item in violation['items']]
            findings.append(dict(type=violation['type'],rule=violation['description'],items=items))
    return findings

if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        result=check(Path(tmp))
    (MODULE/'review/pending-package-spacing.json').write_text(json.dumps(result,indent=2)+'\n')
