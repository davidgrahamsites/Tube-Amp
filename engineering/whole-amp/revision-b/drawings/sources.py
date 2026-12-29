"""Collect component identity and net membership from KiCad. Keep exports out of native workspaces."""
from pathlib import Path
import json
import os
import sys
import subprocess
from xml.etree import ElementTree as ET
from hashlib import sha256
from collections import Counter

REV=Path(__file__).resolve().parents[1]
AMP=REV.parent
ROOT=AMP.parents[1]
LIB=AMP/'three-board-layout'
DESIGN=LIB/'boards'
WHOLE=AMP/'reverb-600/cad'
REVIEW=AMP/'design-review'
SOURCE={'Main':DESIGN/'Renegade_Main.kicad_sch','PowerControl':DESIGN/'Renegade_PowerControl.kicad_sch',
        'Assembly':WHOLE/'Renegade_220V_Reverb.kicad_sch'}
APP=Path('/Applications/KiCad/KiCad.app/Contents')
KPY=os.environ.get('KICAD_PYTHON',str(APP/'Frameworks/Python.framework/Versions/Current/bin/python3'))
CLI=os.environ.get('KICAD_CLI',str(APP/'MacOS/kicad-cli'))


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def read_xml(path):
    tree=ET.parse(path)
    parts={}
    for comp in tree.findall('components/comp'):
        ref=comp.attrib['ref']
        assert ref not in parts
        lib=comp.find('libsource').attrib
        parts[ref]=dict(value=comp.findtext('value'),footprint=comp.findtext('footprint') or '',
            symbol=lib['lib']+':'+lib['part'],page=comp.find('sheetpath').attrib['names'],pins={},
            fields={z.attrib['name']:z.text or '' for z in comp.findall('fields/field')})
    membership={}
    for n in tree.findall('nets/net'):
        name=n.attrib['name']
        assert name not in membership
        pairs=[]
        for pin in n.findall('node'):
            r=pin.attrib['ref']
            k=pin.attrib['pin']
            if k in parts[r]['pins']:
                assert parts[r]['pins'][k]==name
                continue
            parts[r]['pins'][k]=name
            pairs.append([r,k])
        membership[name]=sorted(pairs)
    return parts,membership


def execute(args):
    job=subprocess.run([str(a) for a in args],text=True,capture_output=True)
    if job.returncode:
        raise RuntimeError((args,job.returncode,job.stderr[-1200:],job.stdout[-1200:]))
    return job.stdout.strip()


def export(sch,folder,name,render=False):
    folder.mkdir(parents=True,exist_ok=True)
    xml=folder/(name+'.xml')
    erc=folder/(name+'-erc.json')
    execute([CLI,'sch','export','netlist','--format','kicadxml','-o',xml,sch])
    execute([CLI,'sch','erc','--format','json','--severity-all','-o',erc,sch])
    pages=json.loads(erc.read_text())['sheets']
    items=[v for a in pages for v in a['violations']]
    parts,nets=read_xml(xml)
    if render:
        dest=folder/name
        dest.mkdir(exist_ok=True)
        execute([CLI,'sch','export','svg','-o',str(dest)+'/',sch])
        assert len(list(dest.glob('*.svg')))==len(pages)
    data=dict(source=sch.relative_to(ROOT).as_posix() if sch.is_relative_to(ROOT) else sch.name,
       sheets=len(pages),components=len(parts),nets=len(nets),pins=sum(len(z) for z in nets.values()),
       erc=len(items),types=Counter(h['type'] for h in items),severities=Counter(h['severity'] for h in items))
    (folder/(name+'.json')).write_text(json.dumps(dict(summary=data,parts=parts,nets=nets),indent=1,ensure_ascii=False)+'\n')
    print(name,data,flush=True)
    return data


def capture(folder):
    assert ROOT not in folder.parents and folder!=ROOT
    records=json.loads((REVIEW/'evidence/native.json').read_text())
    for fn,h in records['inputs'].items():
        assert sha(ROOT/fn)==h
    data={}
    for tag,source in SOURCE.items():
        row=export(source,folder,tag)
        prior=records['schematics'][source.stem]
        assert [row[k] for k in ('sheets','components','nets','erc')]==[prior[k] for k in ('sheets','component_count','net_count','violations')]
        data[tag]=row
    print(execute([KPY,'-B',REV/'drawings/pad_reader.py',folder/'copper.json']),flush=True)
    copper=json.loads((folder/'copper.json').read_text())
    for tag,d in copper.items():
        board=DESIGN/f'Renegade_{tag}.kicad_pcb'
        assert sha(board)==d['board_sha256']==records['inputs'][board.relative_to(ROOT).as_posix()]
    for fn,h in records['inputs'].items():
        assert sha(ROOT/fn)==h
    return data


if __name__=='__main__':capture(Path(sys.argv[1]).resolve())
