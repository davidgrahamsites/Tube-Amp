"""Rebuild and audit the Drive change on a fresh, isolated pair in KiCad."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import shutil
from split_check import MAIN,design,prepare,read,sha,E,cli,dump

PATCH=E/'drive-cooling.patch'
INDEX=E/'drive-cooling-check.json'
FILES=[MAIN,MAIN.with_name(design.SHEET)]


def diff(a,b):
    assert a.name==b.name
    run=subprocess.run(['diff','-U','3',str(a),str(b)],capture_output=True,check=False)
    assert run.returncode==1 and not run.stderr
    lines=run.stdout.splitlines(keepends=True)
    return f'--- a/{a.name}\n+++ b/{a.name}\n'.encode()+b''.join(lines[2:])


def verify(root,reference):
    hashes=[sha(p)for p in FILES]
    assert hashes==[reference['inputs'][x.name]for x in FILES]
    work=root/'build'
    work.mkdir()
    b=prepare(work)
    raw=b''.join(diff(a,work/a.name) for a in FILES)
    target=root/'change.patch'
    target.write_bytes(raw)
    prepared=[sha(work/p.name)for p in FILES]
    for a in FILES:shutil.copyfile(a,work/a.name)
    assert [sha(work/p.name)for p in FILES]==hashes
    # Only our newly generated two-file diff is applied, inside TemporaryDirectory.
    run=subprocess.run(['patch','-p1','-F','0','-i',str(target)],cwd=work,capture_output=True,check=True)
    assert [sha(work/p.name)for p in FILES]==prepared
    assert sha(work/design.SHEET)==reference['schematic']
    assert sha(b.with_suffix('.kicad_dru'))==reference['rules']
    assert cli('version').strip()==reference['kicad']
    sch=root/'erc.json'
    pcb=root/'drc.json'
    cli('sch','erc','--format','json','-o',sch,b.with_suffix('.kicad_sch'))
    cli('pcb','drc','--all-track-errors','--refill-zones','--save-board','--schematic-parity',
        '--format','json','-o',pcb,b)
    d=read(pcb)
    e=read(sch)
    check={k:len(d[k])for k in ('ignored_checks','schematic_parity','unconnected_items','violations')}
    check['schematic']=sum(len(x['violations'])for x in e['sheets'])
    assert {'error','warning'}==set(d['included_severities'])==set(e['included_severities'])
    assert check==reference['native'] and not any(check.values())
    assert sha(b)==reference['pcb'],(sha(b),reference['pcb'])
    assert [sha(p)for p in FILES]==hashes
    receipt=dict(candidate=reference,after_replay=check,files=[p.name for p in FILES],bytes=len(raw),
             hunks=raw.count(b'\n@@ -'),patch_sha256=sha(target),generator=sha(Path(__file__)),
             prepared_pcb=prepared[0],replayed_pcb=sha(b),replayed_drive=sha(work/design.SHEET),
             hardware_verified=False,release=False,
             method='Rebuild both changes in a temporary project. Restore both exact B1 files there. Apply the unified diff with zero fuzz. Match both before refill. Recheck the board and all schematic sheets. Match the board hash after refill. The Drive patch already contains all four surface pours. Never stack it on the earlier patch.')
    return raw,receipt


def run(folder,repeat):
    reference=read(INDEX)['candidate'] if repeat else read(folder/'main-split.json')
    for k,v in reference['inputs'].items():
        choices=[p/k for p in (MAIN.parent,Path(__file__).parent,E)]
        assert any(p.is_file() and sha(p)==v for p in choices),k
    with TemporaryDirectory(dir=folder) as name:
        raw,receipt=verify(Path(name),reference)
    if repeat:
        assert PATCH.read_bytes()==raw and read(INDEX)==receipt
    else:
        PATCH.write_bytes(raw)
        dump(INDEX,receipt)
    print('split_delivery.py',receipt['bytes'],receipt['hunks'],receipt['after_replay'],flush=True)


if __name__=='__main__':run(Path(sys.argv[1]).resolve(),'--check' in sys.argv)
