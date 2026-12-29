"""Build Power grids from the sealed copper. Subtract the two inner contours before sampling."""
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
from shapely import Polygon
import sys,math
from early_heat import check,NATIVE,L,CAN,E,read,sha,manifest,save
sys.path[:0]=[str(L/'heat'),str(L/'current')]
import mesh
from adapter import load_board
RECORD=E/'stack.json'


def stats():
    for k in ('geometry','audit'):
        assert read(E/f'power-{k}.json')['pcb_hash']==check()
    assert read(E/'power-audit.json')['source']==sha(Path(__file__).with_name('native_early.py'))
    return manifest(Path(__file__),Path(mesh.__file__),E/'power-audit.json',E/'power-geometry.json',
                    CAN/'evidence/stack.json',L/'current/adapter.py')


def plated_outline(shell,board):
    outer=Polygon(shell)
    assert len(board.edge.interiors)==2 and outer.exterior.equals(board.edge.exterior)
    assert abs(outer.area-board.edge.area-read(L/'early-feed/evidence/identity.json')['slot_area_mm2'])<1.e-5
    return board.edge


@contextmanager
def binding():
    def pcb(tag):
        assert tag=='power'
        return NATIVE
    def geometry(tag,b):
        with patch.object(mesh,'Polygon',lambda shell:plated_outline(shell,b)):
            return original(tag,b)
    original=mesh.geometry
    with patch.multiple(mesh,E=E,pcb=pcb,actual=lambda tag:load_board(pcb(tag)),geometry=geometry):
        yield


def verify(folder):
    doc=read(RECORD)
    assert all(doc[k]==v for k,v in stats().items())
    assert doc['revision']==mesh.version()
    with binding():
        for step in mesh.H:
            file=mesh.path(folder,'power',step)
            assert sha(file)==doc['arrays'][file.name] and doc['stats']['key']==mesh.stamp('power')
    return doc


def build(folder):
    folder.mkdir(exist_ok=True,parents=True)
    inputs=stats()
    with binding():
        record=mesh.build('power',folder)
        files=[mesh.path(folder,'power',h)for h in mesh.H]
    prior=read(CAN/'evidence/stack.json')['stats']
    assert prior['pcb_hash']==inputs['prior'] and record['plate_count']==prior['plate_count']+5
    cut=prior['net_area_mm2']-record['net_area_mm2']
    expected=read(L/'early-feed/evidence/identity.json')['slot_area_mm2']+math.pi*(6-.4**2)/4
    assert abs(cut-expected)<.01,(cut,expected)
    changes={k:w-prior['layer_area_mm2'][k]for k,w in record['layer_area_mm2'].items()}
    save('stack.json',dict(**inputs,stats=record,net_loss_mm2=cut,delta_copper_mm2=changes,
        arrays={f.name:sha(f)for f in files},revision=mesh.version()),compact=False)


if __name__=='__main__':
    assert __debug__
    folder=Path(sys.argv[1])/'early'
    if '--check'not in sys.argv:build(folder)
    data=verify(folder)
    print('material_early.py',data['stats']['plate_count'],data['net_loss_mm2'],data['delta_copper_mm2'])
