"""Recheck the three existing copper layouts against the physical spacing table without saving CAD."""
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import defaultdict,Counter
import sys,hashlib,json,re,shutil,subprocess
HERE=Path(__file__).resolve().parent
L=HERE.parents[0]
E=HERE/'evidence'
sys.path.insert(0,str(L/'native'))
import rules
import domain
import spacing
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())
TARGETS=dict(power=L/'discharge-review/power/PowerControl_B',main=L/'wide-review/main/Main_B',reverb=L/'cad/reverb/Reverb_B')
HOLD=dict(release=False,hardware_verified=False,operation_authorized=False)


def apply(project,text):
    patterns=project['net_settings']['netclass_patterns']
    groups=defaultdict(list)
    for item in patterns:groups[item['netclass']].append(item['pattern'])
    known={row.split('"')[1]:row for row in text.splitlines()if row.startswith('(rule "')}
    assert len(known)==text.count('(rule "')
    extra=[]
    for line in rules.pair_rules(groups):
        label=line.split('"')[1]
        if label in known:
            assert known[label]==line,label
        else:
            extra.append(line)
            known[label]=line
    return text.rstrip()+'\n'+''.join(row+'\n'for row in extra),[v.split('"')[1]for v in extra]


def target(cli,tag):
    stem=TARGETS[tag]
    src=stem.parent
    original=stem.with_suffix('.kicad_dru')
    project=stem.with_suffix('.kicad_pro')
    board=stem.with_suffix('.kicad_pcb')
    code=[Path(__file__),Path(rules.__file__),Path(domain.__file__),Path(spacing.__file__)]
    hashes=lambda:{p.name:sha(p)for p in [board,project,original,*code]}
    before=hashes()
    patched,extra=apply(read(project),original.read_text())
    assert apply(read(project),patched)==(patched,[])
    with TemporaryDirectory(prefix='.pair-check-',dir=L) as d:
        tmp=Path(d)
        (tmp/'library').symlink_to(src.parent/'library',target_is_directory=True)
        out=tmp/tag
        out.mkdir()
        for item in (board,project,src/'fp-lib-table'):shutil.copyfile(item,out/item.name)
        path=out/original.name
        path.write_text(patched)
        result=tmp/'drc.json'
        a=subprocess.run([cli,'pcb','drc','--all-track-errors','--format','json','--severity-all',
                          '--exit-code-violations','-o',result,out/board.name],text=True,capture_output=True)
        assert result.is_file() and a.returncode in (0,5),(a.returncode,a.stdout,a.stderr)
        doc=read(result)
        assert not doc['ignored_checks'] and not doc['unconnected_items']
        assert not [v for v in doc['violations']if 'lib_'in v['type']]
        issue=doc['violations']
        assert bool(a.returncode)==bool(issue)
        record=dict(board=tag,kicad=doc['kicad_version'],inputs=before,augmented_rules=sha(path),added=extra,
            drc_exit=a.returncode,violations=issue,types=dict(Counter(i['type']for i in issue)),opens=0,**HOLD)
    assert hashes()==before
    return record


if __name__=='__main__':
    assert __debug__
    for key in sys.argv[2:]:
        if key=='--check':continue
        d=target(sys.argv[1],key)
        file=E/(key+'.json')
        if '--check'not in sys.argv and not file.exists():file.write_text(json.dumps(d,indent=1,allow_nan=False)+'\n')
        assert d==read(file)
        print('priority.py',key,len(d['added']),len(d['violations']),d['types'],flush=True)
