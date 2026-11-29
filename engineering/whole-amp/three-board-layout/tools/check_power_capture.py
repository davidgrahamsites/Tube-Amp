"""Export the standalone supply sheets and compare every physical pin with the active board."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import os
import subprocess
import xml.etree.ElementTree as ET
import pcbnew as k

MODULE=Path(__file__).resolve().parents[1]
SOURCE=MODULE/'power-sheets/negative_audio_rail.kicad_sch'
BOARD=MODULE/'boards/Renegade_PowerControl.kicad_pcb'
CLI=os.getenv('KICAD_CLI','/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')
EXPECTED={'C212','C213','C214','D208','U7','JC017','JC018'}
BRIDGE={'D201','D202','D203','D204','JC008','JC009','JC014','JC015','JC016'}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def run(source=SOURCE):
    bridge=source.stem=='aux_rectifier'
    expected=BRIDGE if bridge else EXPECTED
    name='rectifier' if bridge else 'negative-audio'
    board=k.LoadBoard(str(BOARD))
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
        no_connects={}
        if bridge:
            for ref in sorted(r for r in expected if r.startswith('D')):
                node=f'unconnected-({ref}-NC-Pad1)'
                assert nets.pop(node)==[(ref,'1')]
                no_connects[ref]='1'
        assert set(nets)==({'CTRL_AC1','CTRL_AC2','BRIDGE_POS','BRIDGE_NEG','CTRL_RAW'} if bridge else {'GND','NEG_RAW','-15V'})
        # A tab has two legs with one pin number, so physical pins are compared as sets.
        pcb_nets={net:set() for net in nets}
        for ref,el in comps.items():
            f=board.FindFootprintByReference(ref)
            assert (f.GetValue(),f.GetFPIDAsString())==(el.findtext('value'),el.findtext('footprint')),ref
            assert f.GetPath().AsString().split('/')[-1]==el.findtext('tstamps'),ref
            for pad in f.Pads():
                if not pad.IsOnLayer(k.F_Cu) and not pad.IsOnLayer(k.B_Cu):
                    continue
                if ref in no_connects and pad.GetNumber()==no_connects[ref]:
                    assert pad.GetNetname() in ('',f'unconnected-({ref}-NC-Pad1)')
                    continue
                pcb_nets[pad.GetNetname()].add((ref,pad.GetNumber()))
        assert nets=={net:sorted(pins) for net,pins in pcb_nets.items()}
        if not bridge:
            mpn=comps['C214'].find("./fields/field[@name='Selected_MPN']")
            assert mpn is not None and mpn.text==board.FindFootprintByReference('C214').GetFieldText('Selected_MPN')=='EEUFR1H220'
        diodes=sorted(no_connects) if bridge else ['D208']
        for diode in diodes:
            names={p.get('pin'):p.get('pinfunction','').split('_')[0] for n in tree.findall('./nets/net') for p in n.findall('node') if p.get('ref')==diode}
            assert names==({'1':'NC','2':'K','3':'A'} if bridge else {'1':'K','2':'A'})
        drawing=MODULE/f'review/{name}-rail.svg'
        svg=(tmp/(source.stem+'.svg')).read_text()
        drawing.write_text('\n'.join(line.rstrip() for line in svg.splitlines())+'\n')
    result=dict(checkpoint='CB-139',source_sha256=digest(source),pcb_sha256=digest(BOARD),
                project_sha256=digest(source.with_suffix('.kicad_pro')),drawing_sha256=digest(drawing),
                matched_refs=sorted(comps),matched_pads=sum(map(len,nets.values()))+len(no_connects),nets=nets,unused_package_pads=no_connects,
                erc_violations=violations,standalone_sheet=True,complete_power_control_hierarchy=False,
                board_footprint_count=len(list(board.GetFootprints())),fabrication_release=False)
    (MODULE/f'review/{name}-capture.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['matched_pads'],'matched pads;',len(violations),'ERC violations')

if __name__=='__main__':
    run()
    run(SOURCE.with_name('aux_rectifier.kicad_sch'))
