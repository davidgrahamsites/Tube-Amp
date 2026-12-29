"""Inspect the reconstructed arc model with the same sampling used in Hertzon's intersection checks."""
from pathlib import Path
import json,sys,shapely
from shapely import affinity
from hertzon.pcbimport import board as B

base=Path('generated')
root=Path(sys.argv[1])/'engineering/whole-amp'
for board,sub in [('T05_Return','return-carrier/revision-k/board'), ('PowerControl_B','revision-b-layout/mated-review/power')]:
    f=root/sub/(board+'.kicad_pcb')
    fs,job,name=B.load([f],arcs=True)
    pl=B.plan(fs,job,name,arcs=True)
    ox,oy=[round(x,9)+0.0 for x in pl.origin]
    drills=[(d.x-ox,d.y-oy) for ds in pl.drills() for d in ds.drill.holes if d.plated]
    centers=shapely.points(drills)
    board_edge=max(B._prepare(pl.board_shape(),ox,oy),key=lambda g:g.area).boundary
    for record in sorted(base.glob(board+'-In?.json')):
        info=json.loads(record.read_text())
        key=record.stem
        raw,q,others=[shapely.from_wkb((base/(key+'-'+stage+'.wkb')).read_bytes()) for stage in ['raw','fixed','others']]
        ix=info['island']-1
        pp=list(others.geoms)
        pp.insert(ix,q)
        curves,failed=B.A.curves(pp,B._ring,B.pinches,B.TOUCH,board_edge)
        shapes=[g.polygon() for g in curves]
        g=shapes.pop(ix)
        nearest=shapely.distance(g,shapes).argmin()
        clearance=shapely.distance(g,shapes[nearest])*1e6
        delta=g.symmetric_difference(raw)
        result=dict(holes_sampled_arc=len(g.interiors),valid_sampled_arc=g.is_valid,
           contact_change_sampled_arc=int((shapely.intersects(g,centers)!=shapely.intersects(raw,centers)).sum()),
           arc_min_neighbor_um=float(clearance),min_neighbor_before_normalization_um=float(min(shapely.distance(raw, list(others.geoms)))*1e6),
           n_arcs_reconstructed=curves[ix].n_arcs,arc_fallbacks_whole_layer=failed,sampled_arc_area_mm2=g.area*1e6,
           raw_to_sampled_arc_xor_ppm=delta.area/raw.area*1e6)
        print(key,result,flush=True)
        (base/(key+'-arc.wkb')).write_bytes(g.wkb)
        (base/(key+'-arc.json')).write_text(json.dumps(result,indent=2)+'\n')
