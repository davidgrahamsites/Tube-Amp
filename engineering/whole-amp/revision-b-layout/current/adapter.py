"""Read the exact board in LoopViz and reconstruct only superseded bridge segments for comparison."""
from pathlib import Path
from dataclasses import replace
import sys
import subprocess
import loopviz
from loopviz.io.base import load_board
from loopviz.geometry import shapes
from loopviz.model.board import Track,Via
from loopviz.model.loop import LoopDefinition
from loopviz.assumptions import SolverSettings
from loopviz.solver.dc import solve_loop, solve_two_terminal

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'capture'))
from paths import read,dump,sha,pcb,E

REVISION='61c04922067636a96c713f387f060f115436bafe'
RHO=.01724*(1+.00393*(80-20))
AMP=1.50


def version():
    path=Path(loopviz.__file__).resolve().parents[2]
    rev=subprocess.check_output(['git','-C',str(path),'rev-parse','HEAD'],text=True).strip()
    assert rev==REVISION and not subprocess.run(['git','-C',str(path),'diff','--quiet','HEAD','--','src']).returncode
    return rev


def actual(tag):
    f=pcb(tag)
    stamp=read(E/(tag+'-native.json'))
    assert stamp['pcb_hash']==sha(f)
    b=load_board(f)
    assert len(b.stackup.copper)==stamp['layers']
    assert not b.stackup.defaults_used
    assert abs(b.stackup.board_thickness_mm-1.6)<1.e-7
    assert [a.thickness_mm for a in b.stackup.copper]==[.07]+[.035]*(stamp['layers']-2)+[.07]
    return b


def before(board,trial):
    names={r[0] for r in trial['tracks']}
    assert names=={'CTRL_AC1','CTRL_AC2','BRIDGE_POS','BRIDGE_NEG'}
    assert not any(z.net in names for z in board.zones+board.arcs)
    b=replace(board,tracks=[t for t in board.tracks if t.net not in names],
                  vias=[v for v in board.vias if v.net not in names])
    for name,k,x,y,u,v,w in trial['tracks']:
        a,c=(x,y),(u,v)
        side=b.copper_layers[0 if k==0 else -1]
        b.tracks.append(Track(a,c,w,side,name,shapes.segment(a,c,w)))
    for name,x,y,d,drill in trial['vias']:
        b.vias.append(Via(x,y,d,drill,b.copper_layers,name,'through',shapes.circle(d,x,y)))
    return b


def finish(board):
    # Change only finished track widths and minimum foil. Keep hole and land geometry explicit.
    stack=replace(board.stackup,copper=[replace(k,thickness_mm=(.060 if k.thickness_mm==.070 else .030))
                                         for k in board.stackup.copper])
    rows=[replace(r,width=.8*r.width,geom=shapes.segment(r.start,r.end,.8*r.width)) for r in board.tracks]
    return replace(board,stackup=stack,tracks=rows)


def settings(amps,step,wall=20):
    # An unbounded solve window uses all available copper on each selected net.
    return SolverSettings(current_a=amps,sigma_s_per_m=1e6/RHO,plating_um=wall,
                          cell_mm=step,window_margin_mm=0,supersample=4)


def loop(board,name,pins,cell,amps=AMP,wall=20):
    record=solve_loop(board,LoopDefinition.parse(pins,name),settings(amps,cell,wall))
    assert record.solution.stats.residual<1.e-6
    return record
