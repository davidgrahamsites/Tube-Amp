"""Extract only the stable U2 plane measurements. No CAD file access or board digest."""
import math
from pathlib import Path
import json
import numpy as np
import shapely as sh
from network import edges

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent/'evidence/native.json'


def verify(plan,recipe):
    ref=recipe['reference']
    native=json.loads(SOURCE.read_bytes())
    row=native['pad33']
    assert not native['release'] and not native['hardware_verified']
    assert native['thickness_mm']==plan['base']['total']
    assert row['count']==ref['selected_via_count'] and row['diameter_mm']==plan['selected']
    assert row['drill_mm']==plan['ti']['drill']
    assert row['solder_area_mm2']==ref['opening_mm2']
    assert row['between_column_supply_paths']==ref['supply_paths']==0
    assert sorted(row['ground_via_direct_faces'])==sorted(ref['full_ground'])
    cover=row['plane_overlap_before_drill_mm2']
    for key in ref['full_ground']:
        assert cover[key]==ref['spread_mm2']==row['spreader_mm2']
    assert abs(cover['In2.Cu']-ref['power_mm2'])<.001
    gap=row['nearest_antipad_gap_mm']
    assert abs(gap-ref['nearest_clearance_mm'])<.0001 and gap>=ref['rule_gap_mm']
    cx,cy=plan['center_mm']
    width=2*max(plan['ti']['x'])+row['diameter_mm']+2*gap
    locations=row['via_rows_y_start_x_end_x_mm']
    expected=sorted(cy+sign*y for sign in (-1,1)for y in plan['end32'])
    for (y,x1,x2),nom in zip(locations,expected,strict=True):
        assert abs(y-nom)<.0001 and abs(x2-x1-width)<.0001 and abs(x1+x2-2*cx)<.0001
    return dict(ground_before_drilling_mm2=ref['spread_mm2'],power_before_drilling_mm2=ref['power_mm2'],
                continuous_void_width_mm=round(width,5),rows=len(locations),columns_with_supply=0)


def contour(plan,recipe,layout,radius):
    # Grow clearances by half a minimum feature. Delete islands before shrinking.
    # Reconstruct one end. The lower end is its reflection about Y=0.
    ti=plan['ti']
    ref=recipe['reference']
    w,h=ti['extent']
    actual=layout['pad']/2+ref['nearest_clearance_mm']
    disks=[sh.Point(sign*x,y).buffer(actual+radius,quad_segs=48)
           for x,y in layout['holes']for sign in (-1,1)]
    grown=sh.union_all(disks)
    assert grown.geom_type=='Polygon'
    merged=sh.Polygon(grown.exterior).buffer(-radius,quad_segs=48)
    assert merged.geom_type=='Polygon'and not merged.interiors
    rows=[]
    for y in plan['end32']:
        cut=merged.intersection(sh.LineString([(-w/2,y),(w/2,y)]))
        assert cut.geom_type=='LineString' and math.isclose(cut.length,5.001,abs_tol=.0001)
        rows.append(cut.length)
    overlap=w*h-2*merged.intersection(sh.box(-w/2,0,w/2,h/2)).area
    return merged,dict(rounding_mm=radius,isolated_copper_pockets_removed_per_end=len(grown.interiors),
            modeled_power_before_drilling_mm2=overlap,area_delta_mm2=overlap-ref['power_mm2'],
            row_spans_mm=rows)


def power_mask(plan,c,void):
    w,h=plan['ti']['extent']
    px,py=c['half_box']
    x=edges(w/2,px,c['pitch'])
    y=edges(h/2,py,c['pitch'])
    cx,cy=(x[1:]+x[:-1])[:,None]/2,(y[1:]+y[:-1])[None,:]/2
    plane=~sh.intersects_xy(void,cx,cy)
    if c.get('remove_power'):plane[:]=False
    # Check no cells at a column midpoint connect through the pattern.
    for row in plan['end32']:
        j=int(np.abs(cy.ravel()-row).argmin())
        assert not plane[cx.ravel()<2.45,j].any()
    fraction=4*((np.diff(x)[:,None]*np.diff(y)[None,:])*plane*((cx<w/2)&(cy<h/2))).sum()
    return plane,float(fraction)
