"""Export the standalone U7 circuit and compare every physical pin with the active board."""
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
EXPECTED={'C212','C213','C214','D208','U7'}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def run():
    board=k.LoadBoard(str(BOARD))
    with TemporaryDirectory() as scratch:
        tmp=Path(scratch)
        xml=tmp/'supply.xml'
        erc=tmp/'erc.json'
        for args in (['export','netlist','--format','kicadxml','-o',xml],
                     ['erc','--format','json','--severity-all','-o',erc],
                     ['export','svg','-o',tmp]):
            subprocess.run([CLI,'sch',*args,SOURCE],check=True,stdout=subprocess.DEVNULL)
        drc=json.loads(erc.read_text())
        violations=[r for sheet in drc['sheets'] for r in sheet.get('violations',[])]
        assert not violations,violations
        tree=ET.parse(xml)
        comps={el.get('ref'):el for el in tree.findall('./components/comp')}
        assert set(comps)==EXPECTED,set(comps)
        nets={n.attrib['name']:sorted((p.attrib['ref'],p.attrib['pin']) for p in n.findall('node'))
              for n in tree.findall('./nets/net')}
        assert set(nets)=={'GND','NEG_RAW','-15V'}
        pcb_nets={net:[] for net in nets}
        for ref,el in comps.items():
            f=board.FindFootprintByReference(ref)
            assert (f.GetValue(),f.GetFPIDAsString())==(el.findtext('value'),el.findtext('footprint')),ref
            assert f.GetPath().AsString().split('/')[-1]==el.findtext('tstamps'),ref
            for pad in f.Pads():
                pcb_nets[pad.GetNetname()].append((ref,pad.GetNumber()))
        assert nets=={net:sorted(pins) for net,pins in pcb_nets.items()}
        mpn=comps['C214'].find("./fields/field[@name='Selected_MPN']")
        assert mpn is not None and mpn.text==board.FindFootprintByReference('C214').GetFieldText('Selected_MPN')=='EEUFR1H220'
        # The symbol library resolves diode pad names independently of PCB net naming.
        names={p.get('pin'):p.get('pinfunction','').split('_')[0] for n in tree.findall('./nets/net') for p in n.findall('node') if p.get('ref')=='D208'}
        assert names=={'1':'K','2':'A'}
        drawing=MODULE/'review/negative-audio-rail.svg'
        svg=(tmp/(SOURCE.stem+'.svg')).read_text()
        drawing.write_text('\n'.join(line.rstrip() for line in svg.splitlines())+'\n')
    result=dict(checkpoint='CB-136',source_sha256=digest(SOURCE),pcb_sha256=digest(BOARD),
                project_sha256=digest(SOURCE.with_suffix('.kicad_pro')),drawing_sha256=digest(drawing),
                matched_refs=sorted(comps),matched_pads=sum(map(len,nets.values())),nets=nets,
                erc_violations=violations,standalone_sheet=True,complete_power_control_hierarchy=False,
                board_footprint_count=len(list(board.GetFootprints())),fabrication_release=False)
    (MODULE/'review/negative-audio-capture.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['matched_pads'],'matched pads;',len(violations),'ERC violations')

if __name__=='__main__':
    run()
