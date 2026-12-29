"""Build all three thermal grids with the reviewed slot contours and copper. Keep the outer datum fixed."""
from pathlib import Path
import math,sys
from shapely import Polygon
from contextlib import contextmanager
from unittest.mock import patch
from binding import E,CAN,L,REF,IDENTITY,NATIVE,HERE,check,manifest,save,sha,read
sys.path[:0]=[str(L/'heat'),str(L/'current')]
import mesh
from adapter import load_board
RECORD=E/'stack.json'


def stamp():
    geometry=read(E/'power-geometry.json')
    audit=read(E/'power-audit.json')
    assert geometry['pcb_hash']==audit['pcb_hash']==check()
    assert geometry['audit_hash']==sha(IDENTITY)
    assert audit['source']==sha(HERE/'measure_board.py')
    assert all(v==sha(L/k)for k,v in audit['inputs'].items())
    return manifest(Path(__file__),Path(mesh.__file__),E/'power-audit.json',E/'power-geometry.json',L/'current/adapter.py',
        CAN/'evidence/stack.json',REF/'evidence/stack.json')


@contextmanager
def drawing():
    generator=mesh.geometry
    def pcb(tag):
        assert tag=='power'
        return NATIVE
    def extract(tag,board):
        def outline(shell):
            outer=Polygon(shell)
            assert len(board.edge.interiors)==2 and outer.exterior.equals(board.edge.exterior)
            assert abs(outer.area-board.edge.area-read(IDENTITY)['slot_area_mm2'])<1.e-5
            return board.edge
        with patch.object(mesh,'Polygon',outline):return generator(tag,board)
    with patch.multiple(mesh,pcb=pcb,E=E,actual=lambda tag:load_board(pcb(tag)),geometry=extract):
        yield


def build(folder):
    folder.mkdir(exist_ok=True,parents=True)
    code=stamp()
    with drawing():
        stats=mesh.build('power',folder)
        files=[mesh.path(folder,'power',h)for h in mesh.H]
    before=read(CAN/'evidence/stack.json')['stats']
    offset=read(REF/'evidence/stack.json')['stats']
    removed=before['net_area_mm2']-stats['net_area_mm2']
    assert abs(removed-(read(IDENTITY)['slot_area_mm2']+math.pi*(6-.4**2)/4))<.01
    assert stats['plate_count']==offset['plate_count']==before['plate_count']+5
    def delta(previous):return {k:v-previous['layer_area_mm2'][k]for k,v in stats['layer_area_mm2'].items()}
    save('stack.json',dict(**code,stats=stats,net_loss_mm2=removed,delta_copper_mm2=delta(before),
         change_from_first_mm2=delta(offset),arrays={path.name:sha(path)for path in files},revision=mesh.version()),compact=False)


def verify(folder):
    result=read(RECORD)
    assert all(result[k]==v for k,v in stamp().items())
    with drawing():
        assert result['revision']==mesh.version() and result['stats']['key']==mesh.stamp('power')
        for h in mesh.H:
            file=mesh.path(folder,'power',h)
            assert result['arrays'][file.name]==sha(file)
    return result


if __name__=='__main__':
    assert __debug__
    target=Path(sys.argv[1])/'board/assembled'
    if '--check' not in sys.argv:build(target)
    result=verify(target)
    print('grid_board.py',result['stats']['plate_count'],result['net_loss_mm2'],result['change_from_first_mm2'])
