"""Compare the editable Main hierarchy with its PCB and the Reverb harness endpoints."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

import pcbnew as k

from check_layout import BOARDS, CLI, MODULE
from check_pedal_loop import circuit
import main_selector
from relay_channels import LIBRARY

DRY = 'PA_RETURN_TO_MIX'


def check_feedback_packages(symbols):
    lib = MODULE/'packages/Renegade_Trial.pretty'
    foil_name = 'VPG_S102C_P3.81mm'
    relay_name = 'Panasonic_AQV256HA_SMD'
    assigned = {foil_name:['R909','R910','R911','R924','R925','R926'], relay_name:['U903']}
    for name,refs in assigned.items():
        assert all(symbols[r].findtext('footprint') == 'Renegade_Trial:'+name for r in refs), refs
    foil = k.FootprintLoad(str(lib),foil_name)
    relay = k.FootprintLoad(str(lib),relay_name)
    def size(x,y):
        return k.VECTOR2I(k.FromMM(x),k.FromMM(y))
    pads = {p.GetNumber():p for p in foil.Pads()}
    assert set(pads)=={'1','2'}
    for pin,x in [('1',-1.905),('2',1.905)]:
        p=pads[pin]
        assert p.GetPosition()==size(x,0) and p.GetDrillSize()==size(1.10,1.10)
        assert p.GetSize()==size(1.90,1.90) and p.GetAttribute()==k.PAD_ATTRIB_PTH
    lands = {p.GetNumber():p for p in relay.Pads()}
    positions = [(-4.15,-2.54),(-4.15,0),(-4.15,2.54),(4.15,2.54),(4.15,0),(4.15,-2.54)]
    assert len(lands)==6
    for pin,(x,y) in enumerate(positions,1):
        pad=lands[str(pin)]
        assert pad.GetPosition()==size(x,y) and pad.GetSize()==size(1.90,1.50)
        assert pad.GetAttribute()==k.PAD_ATTRIB_SMD
    return dict(schematic_assignments=assigned,foil_pitch_mm=3.81,foil_trial_finished_hole_mm=1.10,
                relay_row_centers_mm=8.30,relay_pitch_mm=2.54,relay_adjacent_pad_gap_mm=2.54-1.50)


def check_film_packages(symbols):
    """Compare selected schematic parts and trial land patterns with their package drawings."""
    parts = (
        ('TDK_B32672P6105K000', 18, 11, 18.5, 15, ('C920', 'C921')),
        ('TDK_B32673P6225K289', 26.5, 12, 22, 22.5, ('C924', 'C925')),
        ('TDK_B32774D4226K000', 31.5, 22, 36.5, 27.5, ()),
        ('WIMA_MKS4D052206D00KSSD', 31.5, 13, 24, 27.5, ()),
    )
    results = {}
    for name, length, width, height, pitch, refs in parts:
        maker, mpn = name.split('_')
        for ref in refs:
            component = symbols[ref]
            assert component.findtext('footprint') == 'Renegade_Trial:' + name, ref
            assert component.findtext("fields/field[@name='MPN']") == mpn, ref
        fp = k.FootprintLoad(str(MODULE/'packages/Renegade_Trial.pretty'), name)
        pads = sorted(fp.Pads(), key=lambda pad: pad.GetNumber())
        assert [pad.GetNumber() for pad in pads] == ['1', '2']
        for pad, x in zip(pads, (-pitch/2, pitch/2)):
            assert pad.GetPosition() == k.VECTOR2I(k.FromMM(x), 0)
            assert pad.GetDrillSize() == k.VECTOR2I(k.FromMM(1.5), k.FromMM(1.5))
            assert pad.GetSize() == k.VECTOR2I(k.FromMM(2.8), k.FromMM(2.8))
            assert pad.GetAttribute() == k.PAD_ATTRIB_PTH
        for layer, extra in ((k.F_Fab, 0), (k.F_CrtYd, .25)):
            rect, = [item for item in fp.GraphicalItems() if item.GetLayer() == layer]
            assert rect.GetStart() == k.VECTOR2I(k.FromMM(-length/2-extra), k.FromMM(-width/2-extra))
            assert rect.GetEnd() == k.VECTOR2I(k.FromMM(length/2+extra), k.FromMM(width/2+extra))
        results[mpn] = dict(refs=refs, pitch_mm=pitch, trial_finished_drill_mm=1.5)
        dimension_key = 'catalog_body_LWH_mm' if maker=='WIMA' else 'maximum_body_LWH_mm'
        results[mpn][dimension_key] = [length,width,height]
    return results


def check_pa_smd_packages(symbols):
    axial = symbols['R922'].findtext('footprint')=='Renegade_Selected:Yageo_FMP200_L9.0_D3.9_P15.24'
    bias_smd = ('R923',) if axial else ('R922','R923')
    parts = (
        ('CRCW251224K0FKEG', 'Resistor_SMD:R_2512_6332Metric', ('R920', 'R921')),
        ('CRCW2512470KFKEG', 'Resistor_SMD:R_2512_6332Metric', bias_smd),
        ('CRCW25121M00FKEG', 'Resistor_SMD:R_2512_6332Metric', ('R927',)),
        ('MC1206N4R7C102CT', 'Capacitor_SMD:C_1206_3216Metric', ('C922',)),
    )
    assignments = {}
    for mpn, package, refs in parts:
        library, name = package.split(':')
        fp = k.FootprintLoad(str(LIBRARY/(library+'.pretty')), name)
        pads = list(fp.Pads())
        assert sorted(p.GetNumber() for p in pads) == ['1', '2']
        assert all(p.GetAttribute() == k.PAD_ATTRIB_SMD for p in pads)
        for ref in refs:
            assert symbols[ref].findtext('footprint') == package, ref
            assert symbols[ref].findtext("fields/field[@name='MPN']") == mpn, ref
            assignments[ref] = (mpn, package)
    if axial:
        assert symbols['R922'].findtext("fields/field[@name='MPN']") == 'FMP200FTF52-470K'
        assert symbols['R922'].findtext('value')=='470k'
    return assignments


def capture():
    root = BOARDS/'Renegade_Main.kicad_sch'
    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory)
        xml = base/'native.xml'
        subprocess.run([CLI,'sch','export','netlist','--format','kicadxml','-o',str(xml),str(root)],check=True)
        send=circuit(xml)
        tree=ET.parse(xml)
        erc=base/'erc.json'
        subprocess.run([CLI,'sch','erc','--format','json','--severity-all','-o',str(erc),str(root)],check=True)
        reports=[f for s in json.loads(erc.read_text())['sheets'] for f in s['violations']]
        assert not reports,reports
    syms={v.get('ref'):v for v in tree.findall('.//components/comp')}
    pins={(v.get('ref'),v.get('pin')):net.get('name') for net in tree.findall('.//nets/net') for v in net.findall('node')}
    def net(ref,num):return pins[ref,str(num)]
    def joined(*terminals):
        values={net(*p) for p in terminals}
        assert len(values)==1,(terminals,values)
        return values.pop()
    reservoirs = [f'C{i}' for i in range(801,805)]
    assert joined(('U902',3),*((r,1) for r in reservoirs),('JM904',1))=='PA340_RAIL'
    assert joined(('U902',4),*((r,2) for r in reservoirs),('NT901',1),('JM904',2))=='PA_LOCAL_RETURN'
    assert net('NT901',2)=='GND'
    if syms['JM904'].findtext('footprint'):
        assert syms['JM904'].findtext('footprint') == 'Renegade_Trial:Phoenix_1714971_MKDS5_2_P9.52'
        assert syms['JM904'].findtext("fields/field[@name='MPN']") == '1714971'
    assert joined(('U901',6),('R920',1))=='FX_LV_GAIN_OUT'
    assert joined(('U902',1),('R926',1),('R925',2))!=joined(('U902',2),('C921',2),('R922',2))
    assert net('U902',6)==net('C922',1) and net('U902',7)==net('C922',2)
    assert joined(('U902',5),('R924',1),('R930',1))=='PA_OUT_SENSE'
    bank=[f'R{i}' for i in range(930,950)]
    values=[int(syms[r].findtext('value').rstrip('R')) for r in bank]
    assert Counter(values)=={137:16,133:4}
    for a,b in zip(bank,bank[1:]):joined((a,2),(b,1))
    joined((bank[-1],2),('C924',1))
    joined(('C924',2),('C925',1))
    assert joined(('C925',2),('U903',4),('U904',4))=='PA_COUPLED_PORT'
    assert joined(('U903',6),('C926',1),('L920',1))=='PA_FILTER_IN'
    joined(('L920',2),('C927',1),('L921',1))
    assert joined(('L921',2),('C928',1),('C929',1),('U905',4),('JM901',1))==DRY
    for i,sw in enumerate(('U903','U904','U905')):
        joined((sw,1),('JM905',i*2+1))
        joined((sw,2),('JM905',i*2+2))
        assert net(sw,5).startswith('unconnected-') and net(sw,3).startswith('unconnected-')
    joined(('U904',6),('R950',1));joined(('U905',6),('R951',1))
    assert joined(('R951',2),('R950',2),('C929',2))=='GND'
    board=k.LoadBoard(str(root.with_suffix('.kicad_pcb')))
    reverb=k.LoadBoard(str(BOARDS/'Renegade_Reverb.kicad_pcb'))
    placed={f.GetReference():f for f in board.GetFootprints()}
    def physical(fp):return {p.GetNumber():p.GetNetname() for p in fp.Pads() if p.GetNumber()}
    for ref,fp in placed.items():
        c=syms[ref]
        assert (fp.GetValue(),fp.GetFPIDAsString())==(c.findtext('value'),c.findtext('footprint')),ref
        board_path=fp.GetPath().AsString().split('/')
        assert board_path[-1] in c.findtext('tstamps').split() and board_path[-2] in c.find('sheetpath').get('tstamps'),ref
        assert set(physical(fp))=={p for r,p in pins if r==ref},ref
    def mismatches(pads):
        return [(ref,pad,actual,net(ref,pad)) for ref,pp in pads.items() for pad,actual in pp.items()
                if not (net(ref,pad)==actual or (not actual and net(ref,pad).startswith('unconnected-')))]
    on_board={ref:physical(fp) for ref,fp in placed.items()}
    assert not mismatches(on_board),mismatches(on_board)
    # Audited negatives. Exchanging two pads of a part must be reported as exactly those two pads.
    exchanged={}
    for ref,a,b in [('K2','6','8'),('JM902','1','3')]:
        trial={**on_board,ref:{**on_board[ref],a:on_board[ref][b],b:on_board[ref][a]}}
        found=mismatches(trial)
        assert sorted(row[:2] for row in found)==[(ref,a),(ref,b)],found
        exchanged[f'{ref} pads {a} and {b} exchanged']=[list(row) for row in found]
    selector=None
    if send['contacts']:
        assert main_selector.present(board)
        for ref,(value,package,_) in main_selector.parts().items():
            assert (syms[ref].findtext('value'),syms[ref].findtext('footprint'))==(value,package),ref
        for ref in (r for c in main_selector.CHANNELS.values() for r in c['upper']):
            assert syms[ref].findtext("./fields/field[@name='MPN']")==main_selector.UPPER_MPN,ref
        for channel in main_selector.CHANNELS.values():
            bias = syms[channel['bias']]
            assert bias.findtext("./fields/field[@name='MPN']")==main_selector.BIAS_MPN
        assert syms['K2'].findtext('footprint')==placed['K2'].GetFPIDAsString()
        selector=dict(K2_pins={pin:net('K2',pin) for pin in main_selector.relay_pins()},
                      membership=send['expected'],upper_divider_mpn=main_selector.UPPER_MPN)
    else:
        assert not main_selector.present(board)
    for on_main,on_reverb in [('JM036','JR5'),('JM901','JR1')]:
        a,b=placed[on_main],reverb.FindFootprintByReference(on_reverb)
        assert a.GetFPIDAsString()==b.GetFPIDAsString() and physical(a)==physical(b)
        assert all(p.GetDrillSize()==k.VECTOR2I(1400000,1400000) for p in a.Pads())
    panel=sorted(ref for ref,c in syms.items() if c.find("property[@name='exclude_from_board']") is not None)
    assert panel==['J3','J4']
    harness=json.loads((MODULE/'panel-jack-harness.json').read_text())
    for ref,spec in harness['jacks'].items():
        assert syms[ref].findtext('datasheet')==spec['source']
        assert syms[ref].findtext("./fields/field[@name='MPN']")==spec['part']
    header=harness['header']
    assert syms[header['ref']].findtext("./fields/field[@name='MPN']")==header['part']
    assert [row['pin'] for row in harness['pinout']]==list(range(1,6))
    for row in harness['pinout']:
        assert net(header['ref'],row['pin'])==net(row['socket'],row['terminal'])==row['net']
    supply=harness['receiver_supply']
    assert supply['pins']==['+15V','GND','-15V']
    assert [net(supply['ref'],pin) for pin in (1,2,3)]==supply['pins']
    assert supply['header']==syms[supply['ref']].findtext('value')+'(LF)(SN)'
    ground=harness['grounding']
    contract=json.loads((MODULE/ground['authority']).read_text())
    assert ground['signal_bond']==contract['bond']['id']
    assert [ground['safety_stud'],'1'] in contract['safety_earth_endpoints']
    assert {(row['socket'],row['terminal']) for row in harness['pinout']
            if row['net']==contract['signal_net']}=={('J3','S'),('J4','S')}
    for row in harness['unused']:
        assert net(row['socket'],row['terminal']).startswith('unconnected-')
    pending=sorted(syms.keys()-placed.keys()-set(panel))
    design=[root,*sorted((MODULE/'main-sheets').glob('*.kicad_sch'))]
    return dict(checkpoint=send['checkpoint'],send_topology=send['topology'],selector=selector,
                pad_exchange_controls=exchanged,native_sheets=len(design),native_symbols=len(syms),erc_findings=0,
                main_board_sha256=hashlib.sha256(root.with_suffix('.kicad_pcb').read_bytes()).hexdigest(),
                sheet_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in design},
                checked_placed_components=len(placed),panel_components=panel,awaiting_placement=pending,
                missing_footprint_selection=[r for r in pending if not syms[r].findtext('footprint')],
                local_supply_pins=supply['pins'],signal_bond=ground['signal_bond'],
                panel_connector=header['part'],panel_contacts_checked=len(harness['pinout']),
                feedback_package_checks=check_feedback_packages(syms),
                pa_smd_packages=(check_pa_smd_packages(syms) if syms['C922'].findtext('footprint') else {}),
                film_package_checks=(check_film_packages(syms) if any(
                    syms[r].findtext('footprint') for r in ('C920', 'C921', 'C924', 'C925')) else {}),
                series_drive_resistance_ohm=sum(values),fabrication_release=False)


if __name__=='__main__':
    (MODULE/'review/main-capture.json').write_text(json.dumps(capture(),indent=2)+'\n')
