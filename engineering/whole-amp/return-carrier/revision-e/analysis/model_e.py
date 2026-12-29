"""Use the T05-E geometry with one added input branch. Keep the established copper solver."""
from pathlib import Path
from contextlib import contextmanager
from collections import defaultdict
from unittest.mock import patch
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
HOME=HERE.parent
PREV=HOME.parent/'revision-d'
sys.path.insert(0,str(PREV/'analysis'))
import model_d as old
from model_d import base,planes,n,sha,read,B
BOARD=HOME/'board/T05_Return.kicad_pcb'
PROOF=HOME/'evidence'
E=HERE/'evidence'


class Cache(old.Cache):
    def __truediv__(self,name):
        path=Path(name)
        assert not path.is_absolute() and '..' not in path.parts
        if path.parts[0]=='carrier-b':path=Path('carrier-e',*path.parts[1:])
        return self.work/path


def identify():
    rec=read(PROOF/'seal.json')
    assert rec['parent']==sha(PREV/'evidence/seal.json')
    for folder,field in [(HOME/'board','files'),(PROOF,'evidence'),(HOME,'sources')]:
        assert all(sha(folder/k)==v for k,v in rec[field].items())
    assert not any(rec[k]for k in ('hardware_verified','operation_authorized','release'))
    assert read(PROOF/'geometry.json')['board_sha256']==sha(BOARD)
    assert read(PROOF/'geometry.json')['interruption_mm']==1.
    assert base.version()==read(B/'evidence/seal.json')['proof']['loopviz']
    doc=read(PROOF/'intent.json')
    prev=read(PREV/'evidence/intent.json')
    assert doc==read(PROOF/'identity.json')['components']
    assert len(doc)==62 and doc.keys()-prev.keys()=={'R17'}
    assert {r for r,v in prev.items()if doc[r]!=v}=={'U1'}
    assert doc['R17']['pins']=={'1':'MID_RAW','2':'BIAS5'} and doc['U1']['pins']['5']=='BIAS5'
    assert doc['R17']['value']=='10k' and doc['R17']['fields']['China code']=='C47115530'
    return doc


def build(thin):
    board=base.geom.prepare(BOARD,thin)
    assert (len(board.footprints),len(board.tracks),len(board.vias))==(62,205,63)
    named,pads={},defaultdict(list)
    for pad in board.pads():
        if not pad.number:continue
        if pad.net.startswith('unconnected'):
            assert (pad.ref,pad.number)==('U2','16')
            continue
        key=pad.net.split('/')[-1]
        assert named.setdefault(key,pad.net)==pad.net and key
        pads[key].append(pad.ref+'.'+pad.number)
    assert len(named)==31 and sum(map(len,pads.values()))==146
    assert {p:k for k,row in pads.items()for p in row}=={
        r+'.'+pin:v for r,row in identify().items()for pin,v in row['pins'].items()if v}
    return board,named,pads


def basis(paths,thin):
    doc=old.basis_b([__file__,old.__file__,*paths],thin)
    assert doc['board']==sha(BOARD) and doc['intent']==sha(PROOF/'intent.json')
    return doc


@contextmanager
def native():
    with patch.multiple(n,BOARD=BOARD,E=E,PROOF=PROOF,basis=basis,identify=identify,build=build), \
         patch.multiple(planes,BOARD=BOARD,E=E):
        identify()
        yield


def copper(thin,check):
    board,names,pads=build(thin)
    book=basis([],thin)
    arrays={}
    for net in sorted(names.keys()-base.HEAVY):
        refs=base.DRIVES[net].split()if net in base.DRIVES else sorted(pads[net])
        assert sorted(refs)==sorted(pads[net])
        for pitch in (.0625,.04):
            group,table=base.ports.response(board,names[net],refs,pitch)
            assert np.min(np.linalg.eigvalsh(group['terminal_ohm']))>0
            if pitch==.0625:coarse=group['terminal_ohm']
        group['coarse_ohm']=coarse
        book['groups'][net]=group
        arrays[net]=table
    assert len(arrays)==27 and 'BIAS5' in arrays
    with patch.object(base,'E',E):
        base.save('signal-'+('thin'if thin else 'nominal'),book,arrays,check)


if __name__=='__main__':
    assert __debug__
    import gc
    check='--check'in sys.argv
    with native():
        for key in sys.argv[2:]:
            if key=='--check':continue
            if key=='paths':
                for thin in (False,True):copper(thin,check)
                n.junctions.fit(BOARD,E,check)
            else:
                net,mode,um=key.split(':')
                assert net in planes.LABELS and mode in ('nominal','thin') and um in ('80','160')
                planes.run(Cache(sys.argv[1]),net,mode=='thin',int(um)/1000,check)
            print('model_e.py',key,'checked' if check else 'saved',sha(BOARD)[:12],flush=True)
            gc.collect()
