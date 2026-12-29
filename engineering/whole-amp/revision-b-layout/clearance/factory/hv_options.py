"""Compare local copper alternatives before adopting the two selective In6 windows."""
from contextlib import nullcontext
import argparse
from dataclasses import replace
from pathlib import Path
from shapely.ops import unary_union
from hv_source import BASE,REF,RESULT,read,sha,baseline,spread_build
from hv_inventory import groups
from spread_plan import lines,changes
from hv_inspect import save
from loopviz.model.board import Track
from loopviz.geometry import shapes
from adapter import finish
from branches import solve


def tracks(records,board):
    for n,k,x,y,u,v,w in records:
        a,b = (x,y),(u,v)
        yield Track(a,b,w,board.copper_layers[k],n,shapes.segment(a,b,w))


def test(board):
    source = changes()[1]
    rect = [t for t in source if t[0]=="B_RECT"]
    raw = [t for t in source if t[0]=="B_RAW"]
    split = [t for t in rect if t[2]<179.4]
    split.extend(lines("B_RECT",4,2.,[(183.,7.2),(174.,16.2)]))
    split.extend(lines("B_RECT",4,1.3,[(174.,16.2),(166.4,16.2)]))
    assert len(split)==len(rect)==9
    def model(rows):
        return unary_union([s.geom for s in tracks(rows,board)])
    r,c = model(rect),model(raw)
    layers = groups(board)
    ground1,ground6 = [layers[key]["GND","zone"] for key in ("In1.Cu","In6.Cu")]
    screen = layers["In5.Cu"]["B_SCREEN","trace"]
    north = model([x for x in split if x[1]==4])
    south = model([x for x in split if x[1]==5])
    assert north.disjoint(c) and south.intersects(c)
    variant = replace(board,tracks=[t for t in board.tracks if t.net!="B_RECT"]+list(tracks(split,board)))
    test_model = finish(variant)
    branch = {name:solve(test_model,"B_RECT",["J1106.1"],[name],.5,.1,15) for name in ("D4.1","D6.1")}
    assert all(not v["warnings"] for v in branch.values())
    return dict(source=BASE, local_only=True, unit="mm2",spread_B_RECT_GND=r.intersection(ground6).area,
        rect_In2_ground=r.intersection(ground1).area,rect_In2_raw=r.intersection(c).area,
        rect_In3_short=r.intersection(c).area, rect_In4_raw=r.intersection(c).area,
        rect_In4_and_raw_In2_ground=c.intersection(ground1).area,
        screen_In4_raw=screen.intersection(c).area,split_B_RECT_ground=south.intersection(ground6).area,
        split_tracks=split, split_R_at_80C=branch, step_mm=.1,
        limits="Study geometry and net-only DC estimates. No alternative was placed on an active board.",
        hardware_verified=False,release=False)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--reference",type=Path)
    cli.add_argument("--record",action="store_true")
    args = cli.parse_args()
    obtain = nullcontext((args.reference,None)) if args.reference else spread_build.build(False)
    with obtain as (path,unused):
        result = test(baseline(path))
    file = RESULT/"alternatives.json"
    if args.record:
        save(file,result)
    assert read(file)==result
    print("Split overlap",result["split_B_RECT_ground"])

