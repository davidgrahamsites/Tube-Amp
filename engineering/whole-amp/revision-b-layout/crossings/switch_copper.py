"""Make one passive DB_CH network with three equipotential pads on each board."""
from itertools import combinations
from tempfile import TemporaryDirectory
from pathlib import Path
from math import fsum
from board import HERE,Board
from button_path import draw
import button_loss as pair
from button_loss import adapter,POINTS
from loopviz.solver.network import build_network,TerminalSpec
from loopviz.solver.dc import solve_network

LABELS=['capacitor','source','input']


def models():
    src=Board('power').files[0]
    with TemporaryDirectory(dir=HERE,prefix='.common-')as loc:
        alt=Path(loc)/src.name
        alt.write_text(draw(src.read_text()))
        return [adapter.finish(adapter.load_board(f)) for f in (src,alt)]


def arms(ohms):
    # Pairs in order C-A, C-B, A-B. The opposite side for each node follows in reverse.
    half=fsum(ohms)/2
    return {label:half-v for label,v in zip(LABELS,reversed(ohms),strict=True)}


def solve(model,grid,prior):
    terminals=[TerminalSpec(k,model.find_pads(*k.split('.')))for k in POINTS]
    assert all(t.pads and all(p.net=='DB_CH'for p in t.pads)for t in terminals)
    spec=adapter.settings(.01,grid,15)
    wire=build_network(model,{'DB_CH'},terminals,spec)
    assert not wire.warnings and wire.n_nodes<48000
    ohms=[]
    residuals=[]
    for a,b in combinations(POINTS,2):
        x,y=wire.terminals[a],wire.terminals[b]
        s,_=solve_network(wire,{x:.01,y:-.01},ground=y,direct_max=48000)
        assert s.stats.residual<1.e-6
        residuals.append(s.stats.residual)
        ohms.append(float(s.v[x]/.01))
    parts=arms(ohms)
    assert min(parts.values())>-1.e-8
    parts={k:(0. if abs(v)<1.e-8 else v)for k,v in parts.items()}
    for (x,y),r in zip(combinations(LABELS,2),ohms,strict=True):
        assert abs(parts[x]+parts[y]-r)<1.e-8
    return dict(branch_ohm=parts,pairs_ohm=ohms,pair_only_branch_ohm=arms(prior),
                residual=float(max(residuals)),nodes=wire.n_nodes)


def extract():
    data=pair.check()
    assert adapter.version()==data['revision']
    base,trial=models()
    for grid in pair.GRIDS:
        fresh={}
        for key,model in [('current',base),('one_via',trial)]:
            subset=[q for q in data['sample']if q['grid_mm']==grid]
            assert [q['ends']for q in subset]==[list(z) for z in combinations(POINTS,2)]
            fresh[key]=solve(model,grid,[x[key]['mohm']*.001 for x in subset])
        yield dict(grid_mm=grid,**fresh)
