"""Measure the independent Power trial with KiCad after the positive rail edit."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
sys.path.insert(0,str(L/'film-heat'))
from film_source import read,sha,publish,PCB
TARGET=L/"direct-review"/PCB
import native_readback as native
ROUTE=E/'trace.json'
PRIOR=L/'direct-return/evidence'


def assignments(tag,pins,base):
    assert tag=='power'
    assert len(base)==215
    return {}


def verify(folder):
    doc=read(ROUTE)
    target=(folder/'board/audio'/PCB.name).resolve()
    assert sha(target)==doc['pcb_hash'] and all(sha(L/k)==v for k,v in doc['inputs'].items())
    assert sha(TARGET)==doc['prior']==read(PRIOR/'power-geometry.json')['pcb_hash']
    signed=dict(boards={'power':dict(board_hash=sha(target))})
    with TemporaryDirectory(dir=folder)as temp:
        base=Path(temp)
        (base/'power').mkdir()
        (base/'power'/target.name).symlink_to(target)
        with patch.multiple(native,COUNT={'power':(215,574,546,24,1069,76,5,8)},MATED=base,
             SIGNED=ROUTE,SOURCE={'power':PRIOR},POWER=HERE/'audio_trace.py',AUDIT=Path(__file__),
             assignments=assignments):
            results=native.inspect('power',signed)
    results['power-geometry'].update(contours_from='Read the signed 17 contours in the audio Power trial.')
    return results


if __name__=='__main__':
    assert __debug__
    for name,doc in verify(Path(sys.argv[1])).items():
        publish(E/(name+'.json'),doc,'--check'in sys.argv)
