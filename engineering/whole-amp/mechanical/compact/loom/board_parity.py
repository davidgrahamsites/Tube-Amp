"""Check that B1-T retains the B1 components, headers and mounting conditions."""
from pathlib import Path
import sys,json
from hashlib import sha256
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import read_pcb as board

def check():
    data=json.loads((HERE.parent/'evidence/parts.json').read_bytes())
    match={}
    for key,stem in board.BOARDS.items():
        old=data[key]
        new=board.ROOT/'teardrop-review'
        f=new/key/(stem+'.kicad_pcb')
        h=sha256(f.read_bytes()).hexdigest()
        assert old['board']!=h
        with patch.object(board,'BASE',new):
            current=board.read(key,stem,dict(hash=h))
        assert current['parts'].keys()==old['parts'].keys()
        for ref,item in current['parts'].items():
            expected=old['parts'][ref]
            for field in ('part','yard','origin'):
                assert item[field]==expected[field],(key,ref,field)
            assert sorted(item.get('pads',[]))==sorted(expected.get('pads',[])),(key,ref)
        assert current['tools']==old['tools']
        match[key]=dict(B1=old['board'],B1T=h,components=current['read_count'],
                        headers=sum(k.startswith('J')for k in current['parts']),mounts=len(current['tools']))
    assert sum(r['components']for r in match.values())==449
    assert sum(r['headers']for r in match.values())==57
    return match

if __name__=='__main__':
    assert __debug__
    print('board_parity.py • inspect fitted B1-T parts and pins',flush=True)
    app=board.wx.App(False)
    board.receipt()
    result=check()
    s=json.dumps(result,sort_keys=True,allow_nan=False,indent=1)+'\n'
    f=HERE/'evidence'/'B1T.json'
    if sys.argv[1:]==['--save']:f.write_text(s)
    assert f.read_text()==s
    print({k:[r['components'],r['headers'],r['mounts']]for k,r in result.items()})
