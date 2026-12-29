"""FB-345 read-only KiCad audit. Pass an empty scratch directory for native reports."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
from xml.etree import ElementTree as ET
import argparse
import json
import os
import subprocess

OUT=Path(__file__).resolve().parents[1]/"evidence"
WHOLE=OUT.parents[1]
ROOT=WHOLE.parents[1]
PCB=WHOLE/"three-board-layout"/"boards"
CIRCUIT=WHOLE/"reverb-600"/"cad"
CLI=os.environ.get("KICAD_CLI","/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli")


def identities():
    files=[p for folder in (PCB.parent,CIRCUIT) for p in folder.rglob('*')
           if p.suffix in {'.kicad_sch','.kicad_pcb','.kicad_pro','.kicad_dru','.kicad_sym','.kicad_mod'}
           or p.name in ('sym-lib-table','fp-lib-table')]
    return {str(p.relative_to(ROOT)):sha256(p.read_bytes()).hexdigest() for p in sorted(files)}


def run(scratch, render):
    scratch.mkdir(parents=True,exist_ok=True)
    if any(scratch.iterdir()):
        raise ValueError("Use an empty directory for the temporary inspection exports")
    info={"feedback":"FB-345","kicad":subprocess.check_output([CLI,'version'],text=True).strip(),
          "inputs":identities(),"commands":[],"boards":{},"schematics":{},
          "limits":"No CAD edits. Default project rules, all severities. No board-only schematic paired with Reverb. The 600R-1 whole schematic is a separate baseline."}
    def invoke(p,out,*args):
        cmd=[CLI,*args,'-o',str(out),str(p)]
        result=subprocess.run(cmd,capture_output=True,text=True)
        info['commands'].append(dict(args=[*args,'-o','<scratch>/'+out.name,str(p.relative_to(ROOT))],
                                     exit=result.returncode,log=(result.stdout+result.stderr).replace(str(scratch),'<scratch>')[-350:]))
        if result.returncode or not out.exists():
            raise RuntimeError((cmd,result.returncode,result.stdout,result.stderr))
    for p in sorted(PCB.glob('*.kicad_pcb')):
        out=scratch/(p.stem+'-drc.json')
        paired=p.with_suffix('.kicad_sch').is_file()
        options=['--schematic-parity'] if paired else []
        invoke(p,out,'pcb','drc','--format','json','--severity-all','--all-track-errors',*options)
        report=json.loads(out.read_text())
        rec={"paired":paired}
        for key in ('violations','unconnected_items','schematic_parity'):
            entries=report[key]
            rec[key]=dict(total=len(entries),types=dict(Counter(x["type"] for x in entries)),
                          severity=dict(Counter(x["severity"] for x in entries)))
        settings=json.loads(p.with_suffix('.kicad_pro').read_text())['board']['design_settings']
        rec["ignored_rules"]=[k for k,v in settings.get("rule_severities",{}).items() if v=='ignore']
        rec["drc_exclusions"]=settings.get("drc_exclusions",[])
        rec["issues"]=[dict(kind=x['type'],severity=x['severity'],text=x['description'],
                             items=[a['description'] for a in x.get('items',[])]) for x in report['violations']]
        info['boards'][p.stem]=rec
        print(p.stem,[(k,rec[k]['total']) for k in ('violations','unconnected_items','schematic_parity')],flush=True)
    for p in sorted(PCB.glob('*.kicad_sch'))+[CIRCUIT/'Renegade_220V_Reverb.kicad_sch']:
        out=scratch/(p.stem+'-erc.json')
        invoke(p,out,'sch','erc','--format','json','--severity-all')
        sheets=json.loads(out.read_text())['sheets']
        findings=[x for sheet in sheets for x in sheet['violations']]
        net=scratch/(p.stem+'.xml')
        invoke(p,net,'sch','export','netlist','--format','kicadxml')
        tree=ET.parse(net)
        fields={a.attrib["ref"]:a.findtext('value') for a in tree.findall('components/comp')}
        rec=dict(sheets=len(sheets),component_count=len(fields),net_count=len(tree.findall('nets/net')),
                 types=dict(Counter(a['type'] for a in findings)),severity=dict(Counter(a['severity'] for a in findings)),
                 violations=len(findings),values=fields)
        info['schematics'][p.stem]=rec
        if render:
            folder=scratch/p.stem
            invoke(p,folder,'sch','export','svg')
            rec["renders"]=len(list(folder.glob('*.svg')))
        print(p.stem,{k:v for k,v in rec.items() if k!='values'},flush=True)
    if identities()!=info['inputs']:
        raise RuntimeError('A source changed during inspection')
    info["sources_unchanged"]=True
    (OUT/'native.json').write_text(json.dumps(info,indent=2,ensure_ascii=False)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scratch',type=Path)
    parser.add_argument('--render',action='store_true')
    args=parser.parse_args()
    run(args.scratch.resolve(),args.render)
