"""Render selected board-view windows from filled copper. Coordinate values are board millimeters."""
from html import escape
from shapely import box,get_parts,LineString,Point,union_all
from sheet import read,planes,E
from pathlib import Path
import json,sys

CASES={
 'clock':('power','In6.Cu',['CLK_CH','CLK_REV'],(238,.15,293,34)),
 'reverb':('reverb','In1.Cu',['WET_PWM','WET_ENABLE'],(64,0,96,20)),
 'feedback':('main','In1.Cu',['NFB_NODE','OT_4'],(341,23,388,52)),
 'mixer':('reverb','In1.Cu',['WET_AC','MIX_OUT'],(34,43,80,71.5)),
 'ch':('power','In6.Cu',['CH_ALLOW','CH_Q'],(295,6,319,20.7)),
 'fx':('main','In1.Cu',['FX_TRIM','FX_FB'],(288,53,318,71.5))}

def one(b,ref,nets,cut,add):
    x,y,X,Y=cut
    w,h=round(X-x,3),round(Y-y,3)
    roi=box(*cut)
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="750" role="img">',
         f'<title>{escape(" and ".join(nets))} over {ref} from X {x} and Y {y} mm</title>',
         f'<rect width="{w}" height="{h}" fill="#edf2f6"/>']
    def foil(shape,color):
        p=shape.intersection(roi).simplify(.012,preserve_topology=True)
        row=[]
        for poly in get_parts(p):
            if poly.geom_type!='Polygon' or poly.is_empty:continue
            for loop in [poly.exterior,*poly.interiors]:
                row.append('M'+' '.join(f'{a-x:.3f},{d-y:.3f}'for a,d in loop.coords)+'Z')
        if row:
            out.append(f'<path fill="{color}" fill-rule="evenodd" d="{"".join(row)}"/>')
    foil(planes(b)[ref],'#184364')
    pads=[*list(b.pads()),*b.vias]
    for v in pads:
        if v.net not in [*nets,'GND'] and v.drill:
            foil(v.geom,'#abbed0')
    for name,col in zip(nets,['#ff9f42','#e74476']):
        hit=union_all([q.geom for q in [*pads,*b.tracks]if q.net==name])
        assert roi.intersects(hit)
        foil(hit.buffer(.055),'#152335')
        foil(hit,col)
    for v in pads:
        if not v.drill or not roi.contains(Point(v.x,v.y)):continue
        rim='#6ce3e7'if v.net=='GND'else '#425974'
        out.append(f'<circle cx="{v.x-x:.3f}" cy="{v.y-y:.3f}" r="{v.drill/2:.3f}" fill="#fff" stroke="{rim}" stroke-width="0.11"/>')
    if add:
        px,py=add
        out.append(f'<circle cx="{px-x:.3f}" cy="{py-y:.3f}" r=".55" fill="none" stroke="#fff" stroke-width=".17" stroke-dasharray=".32 .19"/>')
    out.append(f'<rect x="0" y="{h-1.68}" width="6.9" height="1.68" fill="white"/>')
    out.append(f'<path d="M.8,{h-.56}v.22h5v-.22" fill="none" stroke="#19354d" stroke-width=".12"/>')
    out.append(f'<text x="3.3" y="{h-.76}" font-family="sans-serif" font-size=".8" text-anchor="middle" fill="#19354d">5 mm</text>')
    return '\n'.join(out+['</svg>'])+'\n'


if __name__=='__main__':
    assert __debug__
    info=json.loads((E/'studies.json').read_bytes())
    for key,(tag,layer,names,cut) in CASES.items():
        b,h=read(tag)
        q=info['boards'].get(tag,{}).get('cases',[])
        mark=next((a['via']for a in q if a['before']['net']==names[0]),None)
        txt=one(b,layer,names,cut,mark)
        path=E/(key+'.svg')
        if sys.argv[1:]==['--save']:path.write_text(txt)
        assert path.read_text()==txt
        print(key,len(txt))
