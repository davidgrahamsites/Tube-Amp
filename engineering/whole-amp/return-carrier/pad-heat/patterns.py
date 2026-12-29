"""Quarter-board geometry. Axes follow T05. Read no native CAD files."""
import itertools
import math

def layouts(d):
    for name,ys,cap in [('ti_open',d['ti']['y'],False),('ti_cap',d['ti']['y'],True),
                        ('ends_32',d['end32'],False),('ends_16',d['end16'],False),
                        ('selected',d['end32'],False)]:
        yield name,dict(holes=list(itertools.product(d['ti']['x'],ys)),cap=cap,
                        pad=d['selected']if name=='selected'else d['pad'])


def dimensions(d,c):
    ti=d['ti']
    p=c['pad']
    xh,yh=[v/2 for v in ti['extent']]
    ax,ay=[v/2 for v in ti['aperture']]
    width=ti['drill']
    holes=c['holes']
    assert all(0<x<xh-p/2 and 0<y<yh-p/2 for x,y in holes)
    n=sum(4 for x,y in holes if x<ax and y<ay)
    dist=min(math.hypot(max(x-ax,0.),max(y-ay,0.))for x,y in holes)
    tol=d['tolerance']
    shift=tol['drill_shift']+tol['mask_shift_assumed']
    pitch=min(math.dist(a,b)for a,b in itertools.combinations(holes,2))
    stencil=4*ax*ay*ti['stencil']
    bore=n*math.pi*(width/2)**2*d['base']['total']
    return dict(land_mm=p,vias=len(holes)*4,inside=n,open_inside=0 if c['cap']else n,cap=c['cap'],
        pitch_mm=pitch,bore_gap_mm=pitch-width,ring_mm=(p-width)/2,
        outside_cu_margin_mm=min(min(xh-x,yh-y)-p/2 for x,y in holes),
        aperture_to_hole_mm=dist-width/2 if not n else None,
        aperture_to_land_mm=dist-p/2 if not n else None,
        via_shift_gap_mm=dist-width/2-shift if not n else None,
        via_land_to_shifted_mask_mm=dist-p/2-tol['mask_shift_assumed'] if not n else None,
        legacy_component_hole_gap_mm=dist-width/2-shift-tol['oversize_pth_only']/2 if not n else None,
        nominal_x_inner_lip_mm=min(ax-x-width/2 for x,y in holes if x<ax and y<ay)if n else None,
        in2_web_between_rows_mm=pitch-p-2*d['base']['clearance'],
        in2_web_between_columns_mm=1.30-p-2*d['base']['clearance'],
        aperture_mm2=4*ax*ay,wet_paste_volume_mm3=stencil,
        possible_empty_volume_at_200um_bore_mm3=0 if c['cap']else bore,
        possible_empty_volume_to_paste_ratio=0 if c['cap']else bore/stencil)
