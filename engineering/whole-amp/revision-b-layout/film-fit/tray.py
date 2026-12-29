"""Compute positive tray clearances and test a deeper rear wall under the same depth assumptions."""
from shapely.geometry import box, Polygon, Point, LineString
from screen import family
from shapely.affinity import translate
from trial import read,sha,V,L
import sys
sys.path.insert(0,str(L/'board-fit'))
import horizontal as adapter

def supports(pcb):
    """Use the full 6.90 mm support disk as a separate conductive-head stress case."""
    data={}
    def hv(name):
        return family(name) or name in ('HV_A','HV_B','HV_MID_A','HV_MID_B')
    def pad_distance(g,q):
        # A polygon approximation overstates a round lead's clearance between sampled vertices.
        if q.shape in ('circle','oval'):
            a,b,c,d=q.geom.bounds
            rad=min(c-a,d-b)/2
            if q.shape=='circle':return g.distance(Point(q.x,q.y))-rad-3.45
            axis=LineString([(a+rad,b+rad),(c-rad,d-rad)])
            return g.distance(axis)-rad-3.45
        return g.distance(box(*q.geom.bounds))-3.45
    anchors=[p for p in pcb.pads() if p.ref.startswith('H') and not p.number]
    assert len(anchors)==6
    for p in anchors:
        g=Point(p.x,p.y)
        exposed=min((pad_distance(g,q),q.ref+'.'+q.number,q.net) for q in pcb.pads() if q.number)
        hi=min((pad_distance(g,q),q.ref+'.'+q.number,q.net) for q in pcb.pads() if q.number and hv(q.net))
        track=min((g.distance(LineString([t.start,t.end]))-t.width/2-3.45,t.net,t.layer)for t in pcb.tracks if hv(t.net))
        data[p.ref]=dict(center=[p.x,p.y],projected_radius=3.45,nearest_pad=exposed,
                         nearest_hv_land=hi,nearest_hv_track=track)
    return data


def depth(pcb,films,plugs):
    shell=read(adapter.n.SHELL)
    trial=read(adapter.n.TRIAL)
    inside,recess,sinks=adapter.envelope(trial,shell)
    origin=trial['power']
    x,y,z=origin
    width,depth,height=shell['outer_xyz']
    assert [width,depth,height]==[440,130,85]
    assert origin==[30.5,3.25,12.6]
    plane=translate(Polygon(pcb.edge.exterior),x,y)
    assert inside.contains(plane)
    edge=plane.boundary.distance(inside.boundary)
    rows={}
    for ref,shape in {**films,**plugs}.items():
        fixed=translate(shape,x,y)
        assert inside.contains(fixed)
        rows[ref]=dict(tray_wall=fixed.distance(inside.boundary),pocket=fixed.distance(recess),
                       nearest_sink=min(fixed.distance(b)for b in sinks.values()),
                       board_edge=plane.boundary.distance(fixed))
    upper=155
    speaker=109.2+6
    trial_depth=depth+15
    report=L.parent/'mechanical/review/speaker-adapter-fit.html'
    assert '115.2 mm' in report.read_text() and '155 mm' in report.read_text()
    return dict(supports=supports(pcb),origin=origin,tray=[width,depth,height],edge=edge,
                upper_reading=upper,speaker_with_ring=speaker,wall=shell['wall'],
                dimensions=rows,rear_step=shell['rear_step'],
                existing_depth_extra=upper-depth,test_depth=trial_depth,
                deeper_extra=upper-trial_depth,
                shared_depth_shortfall=speaker-(upper-trial_depth),
                existing_shared_depth_shortfall=speaker-(upper-depth),
                sink_face_y=trial['thermal_faces_y'],source_hash=sha(report),
                trial_hash=sha(adapter.n.TRIAL),rejected_deeper_trial=True)

