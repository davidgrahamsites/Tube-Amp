"""Export the standalone supply sheets and compare every physical pin with the active board.

The supply entry is read from the board:
  tabs   CB-144 board. Two soldered winding pads and five FASTON tabs. Receipts keep their CB-144 names.
  keyed  5+2 candidate. Headers JC021 and JC022. Receipts carry the keyed- prefix, so the CB-144 receipts stay.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import os
import re
import subprocess
import xml.etree.ElementTree as ET
import pcbnew as k
import check_keyed_entry

MODULE=Path(__file__).resolve().parents[1]
SOURCE=MODULE/'power-sheets/negative_audio_rail.kicad_sch'
BOARD=MODULE/'boards/Renegade_PowerControl.kicad_pcb'
CLI=os.getenv('KICAD_CLI','/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')
PARTS={'negative-audio':{'C212','C213','C214','D208','U7'},'rectifier':{'D201','D202','D203','D204'}}
ENTRY={'tabs':{'negative-audio':{'JC017','JC018'},'rectifier':{'JC008','JC009','JC014','JC015','JC016'}},
       'keyed':{'negative-audio':{'JC022'},'rectifier':{'JC021'}}}
NETS={'negative-audio':{'GND','NEG_RAW','-15V'},'rectifier':{'CTRL_AC1','CTRL_AC2','BRIDGE_POS','BRIDGE_NEG','CTRL_RAW'}}
# Numbered pins. Rectifier sheet: four rectifiers with three pins each and five entry pins.
# U7 sheet: eleven regulator-circuit pins and two entry pins. Both entries give the same counts.
NAMED_PINS={'negative-audio':13,'rectifier':17}
# Copper lands. A FASTON tab has two legs with one pin number. A keyed header has one land for each pin.
LANDS={'tabs':{'negative-audio':15,'rectifier':20},'keyed':NAMED_PINS}
RECTIFIER=dict(symbol='STPST10H100SB',footprint='ST_STPST10H100SB_DPAK',pins={'1':'A1','2':'K','3':'A2'})
SHARED_FIELDS=('Selected_MPN','Mating_plug','Plug_contacts','Harness','Design_status')


def independent_terminals(source):
    """Confirm that nothing in the library or the sheet joins the two anode pins. Board copper must do it."""
    library=source.with_name('Renegade_Power.kicad_sym').read_text()
    for text in (library,source.read_text()):
        body=text[text.index(f'{RECTIFIER["symbol"]}"'):]
        pins=dict(re.findall(r'\(pin passive line \(at [-\d. ]+\) \(length [\d.]+\) \(name "(\w+)".*?\(number "(\d)"',body)[:3])
        assert pins=={name:number for number,name in RECTIFIER['pins'].items()},pins
        assert '(duplicate_pin_numbers_are_jumpers yes)' not in text and 'jumper_pin_groups' not in text
    package=(MODULE/'packages/Renegade_Trial.pretty'/(RECTIFIER['footprint']+'.kicad_mod')).read_text()
    assert sorted(re.findall(r'\(pad "(\d)"',package))==sorted(RECTIFIER['pins'])
    assert not any(word in package for word in ('jumper','net_tie','duplicate_pad'))

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def pin_name(node):
    """KiCad writes the pin name and number as NAME_NUMBER."""
    return node.get('pinfunction','').rsplit('_',1)[0]

def header(board,tree,comps,ref):
    """Pin by pin comparison of one keyed header: sheet pin, board pad, name, net and position along the row."""
    f=board.FindFootprintByReference(ref)
    el=comps[ref]
    want=check_keyed_entry.pin_map(board)[ref]
    sheet={p.get('pin'):(pin_name(p),n.get('name')) for n in tree.findall('./nets/net') for p in n.findall('node') if p.get('ref')==ref}
    pads=sorted(f.Pads(),key=lambda p:int(p.GetNumber()))
    assert len(pads)==len(sheet)==len(want),ref
    rows=[]
    for index,pad in enumerate(pads):
        number=pad.GetNumber()
        name,net,legend,use=want[number]
        assert sheet[number]==(pad.GetPinFunction(),pad.GetNetname())==(name,net),(ref,number,sheet[number],pad.GetPinFunction(),pad.GetNetname())
        rows.append(dict(pin=number,name=name,net=net,wire=f'W-{ref}-{number}',use=use,
                         pad_centre_mm=[pad.GetPosition().x/1e6,pad.GetPosition().y/1e6],
                         next_pin=pads[index+1].GetNumber() if index+1<len(pads) else None,
                         next_pin_net=pads[index+1].GetNetname() if index+1<len(pads) else None))
    # Neighbouring numbers are neighbouring holes, one pitch apart on one line.
    steps={((b.GetPosition()-a.GetPosition()).x,(b.GetPosition()-a.GetPosition()).y) for a,b in zip(pads,pads[1:])}
    assert len(steps)==1,(ref,steps)
    fields={}
    for name in SHARED_FIELDS:
        value=el.find(f"./fields/field[@name='{name}']")
        assert value is not None and value.text==f.GetFieldText(name),(ref,name)
        fields[name]=value.text
    return dict(value=f.GetValue(),footprint=f.GetFPIDAsString(),pins=rows,row_step_mm=[v/1e6 for v in steps.pop()],fields=fields)

def run(source=SOURCE):
    bridge=source.stem=='aux_rectifier'
    name='rectifier' if bridge else 'negative-audio'
    board=k.LoadBoard(str(BOARD))
    entry='keyed' if check_keyed_entry.present(board) else 'tabs'
    prefix='keyed-' if entry=='keyed' else ''
    expected=PARTS[name]|ENTRY[entry][name]
    with TemporaryDirectory() as scratch:
        tmp=Path(scratch)
        xml=tmp/'supply.xml'
        erc=tmp/'erc.json'
        for args in (['export','netlist','--format','kicadxml','-o',xml],
                     ['erc','--format','json','--severity-all','-o',erc],
                     ['export','svg','-o',tmp]):
            subprocess.run([CLI,'sch',*args,source],check=True,stdout=subprocess.DEVNULL)
        drc=json.loads(erc.read_text())
        violations=[r for sheet in drc['sheets'] for r in sheet.get('violations',[])]
        assert not violations,violations
        tree=ET.parse(xml)
        comps={el.get('ref'):el for el in tree.findall('./components/comp')}
        assert set(comps)==expected,set(comps)
        nets={n.attrib['name']:sorted((p.attrib['ref'],p.attrib['pin']) for p in n.findall('node'))
              for n in tree.findall('./nets/net')}
        assert set(nets)==NETS[name],set(nets)
        # Pins are compared as sets of numbers. Lands are counted one by one.
        pcb_nets={net:set() for net in nets}
        lands=0
        for ref,el in comps.items():
            f=board.FindFootprintByReference(ref)
            assert f is not None,ref
            assert (f.GetValue(),f.GetFPIDAsString())==(el.findtext('value'),el.findtext('footprint')),ref
            assert f.GetPath().AsString().split('/')[-1]==el.findtext('tstamps'),ref
            for pad in f.Pads():
                if not pad.IsOnLayer(k.F_Cu) and not pad.IsOnLayer(k.B_Cu):
                    continue
                pcb_nets[pad.GetNetname()].add((ref,pad.GetNumber()))
                lands+=1
        assert nets=={net:sorted(pins) for net,pins in pcb_nets.items()}
        if not bridge:
            mpn=comps['C214'].find("./fields/field[@name='Selected_MPN']")
            assert mpn is not None and mpn.text==board.FindFootprintByReference('C214').GetFieldText('Selected_MPN')=='EEUFR1H220'
        diodes=sorted(r for r in expected if r.startswith('D'))
        for diode in diodes:
            names={p.get('pin'):p.get('pinfunction','').split('_')[0] for n in tree.findall('./nets/net') for p in n.findall('node') if p.get('ref')==diode}
            assert names==(RECTIFIER['pins'] if bridge else {'1':'K','2':'A'}),(diode,names)
            if bridge:
                # Three separate sheet pins, and the same three names on the board pads.
                pads={p.GetNumber():p.GetPinFunction() for p in board.FindFootprintByReference(diode).Pads() if p.GetNumber()}
                assert pads==names,(diode,pads)
        matched=sum(map(len,nets.values()))
        assert matched==NAMED_PINS[name],matched
        assert lands==LANDS[entry][name],lands
        if bridge:
            independent_terminals(source)
        headers={ref:header(board,tree,comps,ref) for ref in sorted(ENTRY['keyed'][name])} if entry=='keyed' else {}
        drawing=MODULE/f'review/{prefix}{name}-rail.svg'
        svg=(tmp/(source.stem+'.svg')).read_text()
        drawing.write_text('\n'.join(line.rstrip() for line in svg.splitlines())+'\n')
    result=dict(checkpoint='CB-147' if entry=='keyed' else 'CB-144',
                variant=check_keyed_entry.VARIANTS[check_keyed_entry.variant(board)] if entry=='keyed' else 'CB-144 four-diode board with soldered winding pads and five FASTON tabs',
                sheet=str(source),sheet_project=str(source.with_suffix('.kicad_pro')),board=str(BOARD),
                board_project=str(BOARD.with_suffix('.kicad_pro')),kicad_version=drc.get('kicad_version'),
                source_sha256=digest(source),pcb_sha256=digest(BOARD),
                project_sha256=digest(source.with_suffix('.kicad_pro')),symbol_library_sha256=digest(source.with_name('Renegade_Power.kicad_sym')),
                drawing=str(drawing),drawing_sha256=digest(drawing),
                matched_refs=sorted(comps),matched_pads=matched,copper_lands=lands,
                pin_and_land_count=('Each numbered pin has one land.' if lands==matched else
                                    f'{lands-matched} more lands than numbered pins: each FASTON tab has two legs with one pin number.'),
                nets=nets,unused_package_pads={},
                **(dict(keyed_headers=headers) if headers else {}),
                **(dict(rectifier_pin_names={d:RECTIFIER['pins'] for d in diodes},
                        anode_pins_joined_by='board copper only; no jumper in symbol, sheet or footprint') if bridge else {}),
                erc_violations=violations,standalone_sheet=True,complete_power_control_hierarchy=False,
                board_footprint_count=len(list(board.GetFootprints())),fabrication_release=False)
    (MODULE/f'review/{prefix}{name}-capture.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['matched_pads'],'matched pins;',lands,'copper lands;',len(violations),'ERC violations;',entry,'entry')

if __name__=='__main__':
    run()
    run(SOURCE.with_name('aux_rectifier.kicad_sch'))
