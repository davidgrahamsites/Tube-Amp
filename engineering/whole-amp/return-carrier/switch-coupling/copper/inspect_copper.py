"""Compare six prepared Hertzon copper islands with their source polygons."""
from pathlib import Path
import hashlib, json, sys, shapely
from hertzon.pcbimport import board as B
from shapely import affinity, Point, Polygon
import numpy as np

targets = {
    "T05_Return": ("return-carrier/revision-k/board", {3:170,4:345}),
    "PowerControl_B": ("revision-b-layout/mated-review/power", {1:94,3:255,4:401,6:130})
}
out = Path('generated')
root=Path(sys.argv[1])/'engineering/whole-amp'
for board,(sub,ids) in targets.items():
    f=root/sub/(board+'.kicad_pcb')
    h=hashlib.sha256(f.read_bytes()).hexdigest()
    fs,job,name=B.load([f],arcs=True)
    pl=B.plan(fs,job,name,arcs=True)
    ox,oy=[round(x,9)+0.0 for x in pl.origin]
    drills=[(d.x-ox,d.y-oy) for ds in pl.drills() for d in ds.drill.holes if d.plated]
    centers=shapely.points(drills)
    for layer,num in ids.items():
        src=pl.copper_files()[layer+1]
        copper=pl.copper(src)
        notes=[]
        qs=B._prepare(copper,ox,oy,notes)
        assert len(copper)==len(qs)
        assert len(notes)==1 and notes[0][0] is qs[num-1]
        q=qs[num-1]
        p=affinity.translate(copper[num-1],-ox,-oy)
        prep=p.simplify(B.SIMPLIFY,preserve_topology=True)
        locs=B.pinches(B._clean(prep))
        nets=B._net_finder(pl,src,None,ox,oy)(q)
        others=[g for i,g in enumerate(qs) if i!=num-1]
        clearance=min(shapely.distance(q,others))*1e6
        pin=shapely.intersects(p,centers)
        qin=shapely.intersects(q,centers)
        delta=prep.symmetric_difference(q)
        spots=sorted(B.G.polygons_of(delta),key=lambda t:-t.area)
        item=dict(source_sha256=h,board=board,layer=layer,island=num,nets=nets,
            origin_m=[ox,oy],raw_mm2=p.area*1e6,prep_mm2=prep.area*1e6,final_mm2=q.area*1e6,
            pinch_count_before=len(locs),pinch_count_after=len(B.pinches(q)),
            holes=[len(g.interiors) for g in (p,prep,q)],valid=[g.is_valid for g in (p,prep,q)],
            pieces=[len(copper),len(qs)],repair_xor_um2=delta.area*1e12,
            added_um2=q.difference(prep).area*1e12,removed_um2=prep.difference(q).area*1e12,
            raw_to_normalized_xor_um2=p.symmetric_difference(q).area*1e12,
            plated_centers=int(pin.sum()),changed_centers=int((pin!=qin).sum()),min_other_island_um=clearance,
            max_spot_um2=spots[0].area*1e12,
            max_spot_kicad_mm=[round((spots[0].centroid.x+ox)*1e3,6),round(-(spots[0].centroid.y+oy)*1e3,6)])
        print(item,flush=True)
        key=board+'-In'+str(layer)
        (out/(key+'.json')).write_text(json.dumps(item,indent=2)+'\n')
        for label,g in [('raw',p),('prep',prep),('fixed',q),('others',shapely.MultiPolygon(others))]:
            (out/(key+'-'+label+'.wkb')).write_bytes(g.wkb)
    assert hashlib.sha256(f.read_bytes()).hexdigest()==h
