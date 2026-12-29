"""Preserve the air-only route as a rejection test. Never issue a board."""
from routes import *
from unittest.mock import patch
import routes

def rejected():
    k='main'
    net='FX_TRIM'
    b,h=read(k)
    # Search a second time with surface limits applied. Keep the first
    # candidate as an explicit negative control in a temporary board.
    assert find(b,net,'F.Cu',margin=.001) is None
    nodes=find(b,net,'F.Cu',surface=False)
    with tempfile.TemporaryDirectory(prefix='fb516-')as d:
        f=paths(Path(d))/k/(jobs.BOARDS[k]+'.kicad_pcb')
        assert digest(f)==h
        with patch.object(routes,'find',return_value=nodes):
            f.write_text(build(f.read_text(),b,{net:'F.Cu'}))
        report=refill(f,expected_creepage=True)
    assert read(k)[1]==h and not report['accepted']
    return dict(source=h,case='Air limits only. Intentionally incomplete.',nodes=nodes,report=report)

if __name__=='__main__':
    assert __debug__
    d=rejected()
    text=json.dumps(d,indent=1,sort_keys=True,allow_nan=False)+'\n'
    name=E/'rejected.json'
    if sys.argv[1:]==['--save']:name.write_text(text)
    assert name.read_text()==text
    print(d['report']['counts'])
