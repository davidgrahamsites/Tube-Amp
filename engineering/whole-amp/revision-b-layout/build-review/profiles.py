"""Keep the actual fitted board perimeters independent from the print layout."""
import sys
from reconcile import *
from loopviz.io.base import load_board
def profiles(check):
    receipt()
    result={}
    for k,s in BOARDS.items():
        p=BASE/k/(s+'.kicad_pcb')
        board=load_board(p)
        assert not board.warnings and board.edge.is_valid
        assert not board.edge.bounds[0] and not board.edge.bounds[1]
        path=list(board.edge.exterior.coords)
        assert path[0]==path[-1]
        result[k]=dict(hash=digest(p),outline_mm=path)
    write('profiles.json',result,check)
if __name__=='__main__':profiles('--check'in sys.argv)
