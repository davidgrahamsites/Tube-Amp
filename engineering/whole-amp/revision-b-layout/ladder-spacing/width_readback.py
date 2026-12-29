"""Read the temporary widened PCB and all its pads with the native KiCad loader."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
sys.path.insert(0,str(L/'film-heat'))
from film_source import read,sha,publish
import native_readback as native
SIGNED=E/'width.json'
PRIOR=L/'ground-return/evidence'


def verify(folder):
    doc=read(SIGNED)
    target=(folder/'board/ladder/PowerControl_B.kicad_pcb').resolve()
    assert sha(target)==doc['pcb_hash'] and sha(HERE/'spread_trace.py')==doc['code']
    assert doc['prior']==read(PRIOR/'power-geometry.json')['pcb_hash']
    signed=dict(boards={'power':dict(board_hash=sha(target))})
    with TemporaryDirectory(dir=folder)as temp:
        base=Path(temp)
        (base/'power').mkdir()
        (base/'power'/target.name).symlink_to(target)
        with patch.multiple(native,COUNT={'power':(215,574,546,24,1097,77,5,8)},MATED=base,
             SIGNED=SIGNED,SOURCE={'power':PRIOR},POWER=HERE/'spread_trace.py',AUDIT=HERE/'pitch.py',
             assignments=lambda *args:{}):
            results=native.inspect('power',signed)
    geo=read(E/'power-geometry.json')
    assert all(geo[k]==v for k,v in results['power-geometry'].items() if k!='contours_from')
    a=results['power-audit']
    a['inputs'][str(Path(__file__).relative_to(L))]=sha(Path(__file__))
    assert a['planes']==read(PRIOR/'power-audit.json')['planes']
    return a


if __name__=='__main__':
    assert __debug__
    publish(E/'power-audit.json',verify(Path(sys.argv[1])),'--check'in sys.argv)
