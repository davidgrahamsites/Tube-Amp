"""Draw a provisional top-side footprint in millimeters. No assembly tolerance inferred."""
from paths import TRIAL


def pin(no,x,y,w,h,d=0,rad=False):
    if d:
        shape='rect' if no==1 and not rad else 'oval'
        return f'(pad "{no}" thru_hole {shape} (at {x} {y}) (size {w} {h}) (drill {d}) (layers "*.Cu" "*.Mask"))'
    return f'(pad "{no}" smd roundrect (at {x} {y}) (size {w} {h}) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio {min(.2,.05/min(w,h)):.6g}))'


def tail(no,x,y,w,h):
    """Unexposed toe or heel extension. The paste and mask apertures stay unchanged."""
    return f'(pad "{no}" smd rect (at {x} {y}) (size {w} {h}) (layers "F.Cu"))'


def rect(box,layer):
    l,t,r,b=box
    weight=.05 if layer=='F.CrtYd' else .1
    return f'(fp_rect (start {l} {t}) (end {r} {b}) (stroke (width {weight}) (type default)) (fill none) (layer "{layer}"))'


def write(name,desc,box,court,pads,*,dot=None):
    l,t,r,b=box
    q=(l+r)/2
    attr='through_hole' if 'thru_hole' in pads[0] else 'smd'
    data=[f'(footprint "{name}" (version 20241229) (generator "renegade_land") (layer "F.Cu")',
        f'(descr "{desc}. Verify against the actual part before release.")',
        f'(property "Reference" "REF**" (at {q} {t-1.6}) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
        f'(property "Value" "{name}" (at {q} {b+1.6}) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
        f'(attr {attr})',rect(box,'F.Fab'),rect(court,'F.CrtYd')]
    if dot:
        x,y=dot
        data.append(f'(fp_circle (center {x} {y}) (end {x+.2} {y}) (stroke (width 0.12) (type default)) (fill solid) (layer "F.SilkS"))')
    data.extend(pads)
    (TRIAL/(name+'.kicad_mod')).write_text('\n'.join(data+[')'])+'\n')


def pair(name,mpn,pitch,body,drill,pad,*,axial=False,polar=False,room=.5):
    l,h=body
    x=pitch/2
    dx=max(l/2,x+pad/2)+room
    dy=max(h,pad)/2+room
    pads=[pin(no,u,0,pad,pad,drill) for no,u in enumerate((0,pitch),1)]
    write(name,mpn+' review envelope'+('. Check formed leads' if axial else ''),
         (x-l/2,-h/2,x+l/2,h/2),(round(x-dx,3),-dy,round(x+dx,3),dy),pads,
         dot=(0,-1.75) if polar else None)
