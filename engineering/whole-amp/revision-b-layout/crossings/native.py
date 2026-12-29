"""Run board-only negative controls in a private temporary directory. Never save a trial board."""
from collections import Counter
from uuid import uuid5,NAMESPACE_DNS
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import run
import re
import shutil
from board import HERE,read,digest

CLI=Path('/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')
FLAGS=['pcb','drc','--all-track-errors','--severity-all','--format','json']
RECORD=r'\n\t\((?:via|segment|zone)\n.*?\n\t\)'


def remove(source,layers):
    # Preserve the dielectric stack, vias, mechanical restrictions and all other copper.
    def edit(m):
        p=m[0]
        where=re.search(r'\n\t\t\(layer "([^"]+)"\)',p)
        if where and where[1]in layers and ('(segment\n'in p or '(filled_polygon'in p):return ''
        return p
    return re.sub(RECORD,edit,source,flags=re.S)


def direct(source,front):
    def edit(m):
        p=m[0]
        if '(net "BIAS_E")'not in p:return p
        if '(via\n'in p:return ''
        if '(layer "B.Cu")'in p:
            assert '(segment\n'in p
            return p.replace('B.Cu','F.Cu')if front else ''
        return p
    trial=re.sub(RECORD,edit,source,flags=re.S)
    assert source.count('\n\t(via\n')-trial.count('\n\t(via\n')==2
    assert source.count('\n\t(segment\n')-trial.count('\n\t(segment\n')==int(not front)
    return trial


def pad_test(source,donor):
    # Both lands retain the same net. The trial checks collisions only. It does not insert a resistor.
    trial=direct(source,False)
    p,=[k for k in re.findall(r'\n\t\(footprint [^\n]+\n.*?\n\t\)',donor,re.S)
        if '(property "Reference" "R907"' in k]
    assert '(at 282.3 26 90)'in p and p.count('(net "')==2
    p=p.replace('R907','RXTEST').replace('(at 282.3 26 90)','(at 72.5 22.75 90)')
    p=re.sub(r'\(net "[^"]+"\)','(net "BIAS_E")',p)
    p=re.sub(r'\(uuid "([^"]+)"\)',lambda m:f'(uuid "{uuid5(NAMESPACE_DNS,"crossing-"+m[1])}")',p)
    return trial.replace('\n\t(segment\n',p+'\n\t(segment\n',1)


def execute(d,content,more=False,inspect=None):
    with TemporaryDirectory(prefix='.cross-',dir=HERE)as loc:
        target=Path(loc)/d.files[0].name
        target.write_text(content)
        for f in d.files[1:3]:shutil.copyfile(f,target.with_suffix(f.suffix))
        table=d.files[0].parent/'fp-lib-table'
        (target.parent/table.name).write_text(table.read_text().replace('${KIPRJMOD}',str(table.parent)))
        out=target.with_suffix('.json')
        extra=['--refill-zones','--save-board']if inspect else []
        run([CLI,*FLAGS,*extra,'-o',out,target],check=True,capture_output=True,text=True)
        rec=read(out)
        assert not rec['ignored_checks']
        counts=Counter(v['type']for v in rec['violations'])
        opens=rec['unconnected_items']
        result=dict(opens=len(opens),findings=dict(sorted(counts.items())))
        if inspect:result.update(inspection=inspect(target.read_text()))
        if more:
            result['details']=[dict(kind=q['type'],reason=q['description'],
                objects=[p['description']for p in q['items']])for q in rec['violations']+opens]
        return result
