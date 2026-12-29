"""Issue only the corrected Reverb PCB. Compare the refill with an independent native replay."""
import tempfile,subprocess
from collections import Counter
from unittest.mock import patch
import sexpdata
from entry import *
sys.path.insert(0,str(L/'board-set'))
import validate

def shapes(text):
    result=[]
    for item in sexpdata.loads(text)[1:]:
        if type(item)!=list: continue
        if str(item[0])=='zone':
            item=[v for v in item if not isinstance(v,list) or str(v[0]) not in ('filled_polygon','fill_segments')]
        result.append(sexpdata.dumps(item))
    return Counter(result)


def readback(folder):
    data=inputs()
    assert folder.parent==L and not folder.is_symlink()
    assert not any(a.is_symlink()for a in folder.rglob('*'))
    assert set(data)=={str(x.relative_to(folder)) for x in folder.rglob('*')
                       if x.is_file() and x.name not in ('CONTEXT.md','Reverb_B.kicad_prl') and x.parent!=folder}
    actual={k:sha(folder/k)for k in data}
    assert [k for k in data if data[k]!=actual[k]]==[str(NAME)]
    source=reroute(PRE.read_text())
    text=(folder/NAME).read_text()
    match=shapes(text)
    assert match==shapes(source) and text.count('(filled_polygon')>0
    for a,b in (MOVES['JR1'][::-1],MOVES['C601'][::-1],('7.4 60.1','7.4 59.1')):
        assert a in source and shapes(source.replace(a,b,1))!=match
    return actual


def replay(cli):
    with tempfile.TemporaryDirectory(prefix='.entry-replay-',dir=L)as scratch:
        temp=Path(scratch)
        temp.rmdir()
        build(temp)
        subprocess.run([cli,'pcb','drc','--severity-all','--all-track-errors','--exit-code-violations',
            '--refill-zones','--save-board','--schematic-parity','--format','json','-o',temp/'checks.json',temp/NAME],
            check=True,capture_output=True)
        return readback(temp)


def main(cli,folder):
    active=folder==ROOT
    assert active or (folder.parent==L and folder.name=='.entry-jr1' and not ROOT.exists())
    data=readback(folder)
    assert replay(cli)==data,'different native replay'
    if not active:
        ROOT.mkdir()
        for name in data:
            (ROOT/name).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(folder/name,ROOT/name)
    with tempfile.TemporaryDirectory()as d, patch.object(validate,'OUT',ROOT):
        result=validate.validate(cli,'reverb',Path(d))
    assert readback(ROOT)==data
    record=dict(parent=sha(PROOF),factory=sha(HERE/'entry.py'),test=sha(Path(__file__)),
            inputs=inputs(),candidate=data,readback=result,moves_mm=MOVES,changed_paths=PATHS,
            replay=True,negative_controls=3,**HOLD)
    payload=json.dumps(record,sort_keys=True,indent=2)+'\n'
    receipt=E/'project.json'
    if active:assert receipt.read_text()==payload
    else:receipt.write_text(payload)
    print('verify_entry.py',data[str(NAME)],len(data),'files',result['checks'],flush=True)


if __name__=='__main__':
    assert __debug__
    main(sys.argv[1],ROOT if sys.argv[2]=='--check'else Path(sys.argv[2]).resolve())
