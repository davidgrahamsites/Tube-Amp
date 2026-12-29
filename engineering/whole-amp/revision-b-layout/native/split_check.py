"""Check the R22 pair and cooling areas as a removable change to B1. Keep rules intact."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import sys
from cooling_trial import MAIN,PATCH,RECORD,E,sha,read,cli,dump,rebuild
import split_cell as design


def prepare(root):
    p=MAIN.parent
    for f in p.iterdir():
        if f.suffix in ('.kicad_pro','.kicad_dru','.kicad_sch'):
            if f.suffix=='.kicad_sch':assert f'"{design.NEW}"' not in f.read_text()
            shutil.copyfile(f,root/f.name)
        if f.name in ('fp-lib-table','sym-lib-table'):
            (root/f.name).write_text(f.read_text().replace(chr(36)+'{KIPRJMOD}',str(p.resolve())))
    f=root/design.SHEET
    f.write_text(design.sheet(f.read_text()))
    b=root/MAIN.name
    source=rebuild(MAIN.read_text(),PATCH.read_text())
    b.write_text(design.board(source))
    return b


def check(root):
    base=read(RECORD)
    assert sha(MAIN)==base['base'] and sha(MAIN.with_suffix('.kicad_dru'))==base['rules']
    files=[MAIN,MAIN.with_suffix('.kicad_pro'),MAIN.with_suffix('.kicad_dru'),*MAIN.parent.glob('*.kicad_sch'),
           Path(__file__),Path(design.__file__),Path(__file__).with_name('cooling_trial.py'),PATCH,RECORD]
    def inputs():return {p.name:sha(p)for p in files}
    before=inputs()
    b=prepare(root)
    for cmd,args in [('sch',('erc',)),('pcb',('drc','--all-track-errors','--refill-zones','--save-board','--schematic-parity'))]:
        source=b if cmd=='pcb' else b.with_suffix('.kicad_sch')
        target=root/(cmd+'.json')
        cli(cmd,*args,'--format','json','-o',target,source)
    erc=read(root/'sch.json')
    drc=read(root/'pcb.json')
    checks={k:drc[k]for k in ('ignored_checks','schematic_parity','unconnected_items','violations')}
    checks['schematic']=[r for q in erc['sheets'] for r in q['violations']]
    for key,errors in checks.items():
        if errors:print(key,len(errors),str(errors[:3])[:1170],flush=True)
    assert not any(checks.values())
    assert before==inputs() and sha(b.with_suffix('.kicad_dru'))==base['rules']
    assert {'error','warning'}==set(drc['included_severities'])==set(erc['included_severities'])
    return dict(inputs=before,source=sha(MAIN),pcb=sha(b),schematic=sha(root/design.SHEET),
      kicad=cli('version').strip(),ref=design.NEW,component=design.PART,new_y_mm=list(design.PADS),
      native={k:len(v) for k,v in checks.items()},rules=base['rules'],hardware_verified=False,release=False)


def run(folder):
    with TemporaryDirectory(dir=folder) as tmp:
        here=Path(tmp)
        receipt=check(here)
        out=folder/'main-split.kicad_pcb'
        (here/MAIN.name).replace(out)
        (here/design.SHEET).replace(out.with_suffix('.kicad_sch'))
        dump(out.with_suffix('.json'),receipt)
        print('split_check.py',receipt['pcb'],receipt['native'],flush=True)


if __name__=='__main__':run(Path(sys.argv[1]).resolve())
