"""Package and verify the four surface pours in an isolated KiCad project."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import shutil
import subprocess
import sys
import re

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'capture'))
from paths import pcb,sha,E,read,dump,cli

MAIN=pcb('main')
PATCH=E/'main-cooling.patch'
INDEX=E/'main-cooling-check.json'
RECORD=E/'r21-pair.json'
POURS=('R21 supply front','R21 supply back','R22 front','R22 back')


def export(source,info):
    # Save an insertion-only unified diff. Never ship a second copy of the board.
    assert source.is_file() and sha(source)==info['trial']
    q=subprocess.run(['diff','-U','3',str(MAIN),str(source)],capture_output=True)
    assert q.returncode==1 and not q.stderr
    lines=q.stdout.decode('utf-8').splitlines(keepends=True)
    head='--- a/'+MAIN.name+'\n+++ b/'+MAIN.name+'\n'
    return head+''.join(lines[2:])


def rebuild(original,change):
    if not change.startswith('--- a/'+MAIN.name+'\n+++ b/'+MAIN.name+'\n'):
        raise ValueError('Unexpected patch target')
    lines=original.splitlines(keepends=True)
    before=[]
    i=0
    counts=[]
    for text in change.splitlines(keepends=True)[2:]:
        if text.startswith('@@'):
            h=re.fullmatch(r'@@ -(\d+),(\d+) \+(\d+),(\d+) @@.*\n',text)
            if h is None:raise ValueError('Bad hunk header')
            old,n,new,m=map(int,h.groups())
            if old<=i:raise ValueError('Overlapping hunks')
            before.extend(lines[i:old-1])
            i=old-1
            if len(before)!=new-1:raise ValueError('Wrong insertion point')
            counts.append([n,m])
        elif text.startswith(' ') and counts:
            if lines[i]!=text[1:]:raise ValueError('Context changed')
            i+=1
            before.append(text[1:])
            counts[-1][0]-=1
            counts[-1][1]-=1
        elif text.startswith('+') and counts:
            before.append(text[1:])
            counts[-1][1]-=1
        else:raise ValueError('Only insertions are accepted')
    if not counts or any(r!=[0,0] for r in counts):raise ValueError('Incomplete patch')
    return ''.join(before+lines[i:])


def checked(text,info):
    original=MAIN.read_text()
    if sha(MAIN)!=info['base']:raise ValueError('B1 board has changed')
    new=rebuild(original,text)
    if sha256(new.encode()).hexdigest()!=info['trial']:raise ValueError('Trial hash mismatch')
    for name in POURS:
        item=f'(name "{name}")'
        assert new.count(item)==1 and item not in original
    assert new.count('\n\t(zone\n')-original.count('\n\t(zone\n')==4
    return new


def check_change(text,info):
    for bad in (text.replace('R21 supply front','R21 supply other',1),
                text.replace('+\t(zone','-\t(zone',1),text[:-6],text.replace('b/'+MAIN.name,'b/Another',1)):
        assert bad!=text
        try:checked(bad,info)
        except (ValueError,IndexError):continue
        raise AssertionError('Bad patch accepted')


def verify(text,info,folder):
    original=sha(MAIN)
    body=checked(text,info)
    check_change(text,info)
    files=[p for p in MAIN.parent.iterdir() if p.suffix in ('.kicad_pro','.kicad_dru','.kicad_sch') or p.name in ('sym-lib-table','fp-lib-table')]
    digest={p.name:sha(p) for p in files}
    assert digest[MAIN.with_suffix('.kicad_dru').name]==info['rules']
    with TemporaryDirectory(dir=folder) as d:
        target=Path(d)/MAIN.name
        for p in files:
            dest=target.parent/p.name
            if p.suffix:shutil.copyfile(p,dest)
            else:dest.write_text(p.read_text().replace('${KIPRJMOD}',str(MAIN.parent)))
        target.write_text(body)
        assert sha(target)==info['trial']
        report=target.with_suffix('.json')
        cli('pcb','drc','--format','json','--refill-zones','--all-track-errors','--schematic-parity',
            '--exit-code-violations','-o',report,target)
        q=read(report)
        counts={k:len(q[k]) for k in ('violations','unconnected_items','ignored_checks','schematic_parity')}
        assert sorted(q['included_severities'])==['error','warning'] and not any(counts.values())
        assert sha(target)==info['trial'] and sha(MAIN)==original
    return dict(verified_project_inputs=digest,base=original,trial=info['trial'],patch=sha256(text.encode()).hexdigest(),
        source=sha(RECORD),reader=sha(Path(__file__)),kicad=cli('version').strip(),pours=POURS,mutations_rejected=4,
        added_lines=body.count('\n')-MAIN.read_text().count('\n'),native=counts,release=False,hardware_verified=False)


if __name__=='__main__':
    root=Path(sys.argv[1]) if len(sys.argv)>1 else None
    meta=read(RECORD)
    create=len(sys.argv)>2 and sys.argv[2]=='--pack'
    change=export(root/'spread-pair.kicad_pcb',meta) if create else PATCH.read_text()
    result=verify(change,meta,root)
    if create:
        PATCH.write_text(change)
        dump(INDEX,result)
    else:
        saved=read(INDEX)
        assert all(result[k]==saved[k] for k in result if k not in ('pours','kicad'))
        assert list(POURS)==saved['pours']
    print('cooling_trial.py',result['kicad'],result['added_lines'],result['native'],result['trial'])
