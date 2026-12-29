"""Check the Main access revision against its source. Compare an independent native refill."""
from unittest.mock import patch
from lid_main import *
sys.path.insert(0,str(L/'board-set'))
import validate
sys.path.insert(0,str(L/'reverb-entry'))
from verify_entry import shapes


def check(folder,lib):
    assert folder.parent==L and not folder.is_symlink()
    assert not any(a.is_symlink()for a in folder.rglob('*'))
    data=source()
    assert set(data)=={str(x.relative_to(folder))for x in folder.rglob('*')if x.is_file()
        and x.name not in ('CONTEXT.md','Main_B.kicad_prl')and x.parent!=folder}
    actual={k:sha(folder/k)for k in data}
    assert {k for k in data if data[k]!=actual[k]}=={str(NATIVE),LIB,SCH}
    for rel in (LIB,SCH):
        expected=(P/rel).read_text().replace(FIRST,SECOND).replace(OLD,NEW)
        assert expected==(folder/rel).read_text()
    target=drawing(replace((P/NATIVE).read_text(),lib/(SECOND+'.kicad_mod')))
    raw=(folder/NATIVE).read_text()
    assert raw.count('(filled_polygon')>0
    match=shapes(raw)
    assert match==shapes(target)
    for a,b in [('8.585','11.585'),('JM903','JM933'),(SECOND,FIRST)]:
        assert a in target and shapes(target.replace(a,b,1))!=match
    return actual


def replay(cli,lib):
    with TemporaryDirectory(prefix='.panel-replay-',dir=L)as scratch:
        temp=Path(scratch)
        temp.rmdir()
        build(temp,lib,drawing)
        subprocess.run([cli,'pcb','drc','--severity-all','--all-track-errors','--exit-code-violations',
            '--refill-zones','--save-board','--schematic-parity','--format','json','-o',temp/'audit.json',temp/NATIVE],
            check=True,capture_output=True)
        return check(temp,lib)


def issue(cli,lib,folder):
    active=folder==OUT
    assert active or (folder.parent==L and folder.name.startswith('.panel-')and not OUT.exists())
    data=check(folder,lib)
    assert replay(cli,lib)==data,'different native replay'
    if not active:
        OUT.mkdir()
        for name in data:
            (OUT/name).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(folder/name,OUT/name)
    with TemporaryDirectory()as d,patch.object(validate,'OUT',OUT):
        result=validate.validate(cli,'main',Path(d))
    assert check(OUT,lib)==data
    files=[HERE/p for p in ('panel.py','forward.py','lid_main.py','verify_main.py')]
    receipt=E/'project.json'
    rec=dict(parent=sha(BASE),factory={f.name:sha(f)for f in files},footprint=sha(lib/(SECOND+'.kicad_mod')),
        inputs=source(),candidate=data,readback=result,moves_mm={**MOVES,**{k:[0,-3]for k in CONNECTORS}},
        headers=CONNECTORS,from_part=OLD,trial_part=NEW,replay=True,negative_controls=3,**HOLD)
    text=json.dumps(rec,sort_keys=True,indent=2)+'\n'
    if active:assert receipt.read_text()==text
    else:receipt.write_text(text)
    print('verify_main.py',data[str(NATIVE)],len(data),'files',result['checks'],flush=True)


if __name__=='__main__':
    assert __debug__
    issue(sys.argv[1],Path(sys.argv[2]),OUT if sys.argv[3]=='--check'else Path(sys.argv[3]).resolve())
