"""Use the sealed T05-F geometry. Inject the divider current at J7.1 on the 15 V plane."""
from pathlib import Path
from contextlib import contextmanager
from collections import defaultdict
from unittest.mock import patch
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
HOME=HERE.parent
PREV=HOME.parent/'revision-e'
sys.path.insert(0,str(HOME.parent/'revision-d/analysis'))
import model_d as old
from model_d import base,planes,n,sha,read,B
BOARD=HOME/'board/T05_Return.kicad_pcb'
PROOF=HOME/'evidence'
E=HERE/'evidence'


LABELS={k:['J7.1' if t=='R1.1' else t for t in row]for k,row in planes.LABELS.items()}
assert LABELS['BENCH_15V'][5]=='J7.1' and 'R1.1' not in LABELS['BENCH_15V']


class Cache(old.Cache):
    def __truediv__(self,name):
        path=Path(name)
        assert not path.is_absolute() and '..' not in path.parts
        if path.parts[0]=='carrier-b':path=Path('carrier-f',*path.parts[1:])
        return self.work/path


def identify():
    rec=read(PROOF/'seal.json')
    assert rec['parent']==sha(PREV/'evidence/seal.json')
    for folder,field in [(HOME/'board','files'),(PROOF,'evidence'),(HOME,'sources')]:
        assert all(sha(folder/k)==v for k,v in rec[field].items())
    assert not any(rec[k]for k in ('hardware_verified','operation_authorized','release'))
    assert read(PROOF/'geometry.json')['board_sha256']==sha(BOARD)
    assert {k:v['gap_mm']for k,v in read(PROOF/'geometry.json')['series_breaks'].items()}==dict(R17=1.,R18=2.1,R19=2.1,J7=2.5)
    assert base.version()==read(B/'evidence/seal.json')['proof']['loopviz']
    doc=read(PROOF/'intent.json')
    prev=read(PREV/'evidence/intent.json')
    assert doc==read(PROOF/'identity.json')['components']
    assert len(doc)==65 and doc.keys()-prev.keys()=={'R18','R19','J7'}
    assert {r for r,v in prev.items()if doc[r]!=v}=={'R1','C10','C11'}
    assert doc['R17']['pins']=={'1':'MID_RAW','2':'BIAS5'} and doc['U1']['pins']['5']=='BIAS5'
    assert doc['R17']['value']=='10k' and doc['R17']['fields']['China code']=='C47115530'
    assert doc['J7']['pins']=={'1':'BENCH_15V','2':'R1_TOP'} and doc['J7']['pad_only']
    for ref,suffix,pin in [('R18','P','10'),('R19','N','11')]:
        assert doc[ref]['value']=='499' and doc[ref]['fields']['Trial part']=='ERA-8AEB4990V'
        assert doc[ref]['pins']=={'1':'AC_'+suffix,'2':'LIN'+suffix}
        assert doc['U2']['pins'][pin]=='LIN'+suffix and doc['C'+pin]['pins']['2']=='AC_'+suffix
    return doc


def build(thin):
    board=base.geom.prepare(BOARD,thin)
    assert (len(board.footprints),len(board.tracks),len(board.vias))==(65,211,62)
    named,pads={},defaultdict(list)
    for pad in board.pads():
        if not pad.number:continue
        if pad.net.startswith('unconnected'):
            assert (pad.ref,pad.number)==('U2','16')
            continue
        key=pad.net.split('/')[-1]
        assert named.setdefault(key,pad.net)==pad.net and key
        pads[key].append(pad.ref+'.'+pad.number)
    assert len(named)==34 and sum(map(len,pads.values()))==152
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
         patch.multiple(planes,BOARD=BOARD,E=E,LABELS=LABELS):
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
    assert len(arrays)==30 and {'BIAS5','R1_TOP','AC_P','AC_N'}<=arrays.keys()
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
            print('model_f.py',key,'checked' if check else 'saved',sha(BOARD)[:12],flush=True)
            gc.collect()
