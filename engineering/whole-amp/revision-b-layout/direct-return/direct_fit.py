"""Recheck every intercepted pair and mating envelope on the shorter route."""
from pathlib import Path
from unittest.mock import patch
import sys
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
sys.path[:0]=[str(L/'film-fit'),str(L/'film-heat')]
import place,fitting
from film_source import publish,sha,read,PCB
SOURCE=E/'project.json'
ROUTE=E/'route.json'
OUT=L/'direct-review'


def run():
    doc=read(SOURCE)
    settings=read(ROUTE)
    assert all(sha(OUT/k)==v for k,v in doc['candidate'].items())
    assert all(sha(L/k)==v for k,v in doc['factory'].items())
    board=OUT/PCB
    assert sha(board)==settings['pcb_hash']==doc['readback']['board_hash']
    a,b=sorted({v for k,v in settings['moves'].values()})
    assert (a,b)==(93.65,101.27)
    with patch.object(place,'BLEED',[a,b]):
        result=fitting.board_fit(board)
    result.update(parent=settings['prior'],route_hash=sha(ROUTE),checked_by=sha(Path(__file__)),
                  native_hash=sha(SOURCE))
    assert result['candidate']==sha(board) and result['isolation']['count']==17
    assert result['isolation']['zone_reliefs']==34 and result['isolation']['min_surface_extra']>=0
    assert result['center_displacement']['0.25']['minimum']>=10
    return result


if __name__=='__main__':
    assert __debug__
    result=run()
    publish(E/'clearance.json',result,'--check'in sys.argv)
    print('direct_fit.py',len(result['interfaces']),result['isolation']['pairs'],result['isolation']['min_web'],
          result['isolation']['min_air'],result['isolation']['min_surface_extra'])
