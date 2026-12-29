"""Solve in courtyard centers. Convert degrees to KiCad footprint origins only at the boundary."""
from pathlib import Path
import sys
import json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'constraints'))
from domain import entry, distance, gap, read


def rot(x,y,angle):
    assert angle%90==0
    return [(x,y),(y,-x),(-x,-y),(-y,x)][(angle//90)%4]


def model(path,tag):
    q=read(path/(tag+'-parts.json'))
    classes=entry(tag)
    config=read(HERE/'datum.json')[tag]
    parts={}
    for ref,obj in q['parts'].items():
        lib=q['data'][obj['footprint']]
        l,t,r,b=lib['court'] or lib['box']
        cx,cy=(l+r)/2,(t+b)/2
        pads=[]
        for k,(num,x,y,w,h,rad,dx,dy) in enumerate(lib['pads']):
            net=obj['pins'].get(num) or ('NC_'+ref+'_'+str(k))
            level=classes[net]['level'] if net in classes else 'process'
            if not num and dx>0:level='milling'
            pads.append((num,net,level,x-cx,y-cy,w,h,rad,dx,dy))
        # Leave room for the ends of routed slots and their silk clearance.
        for _,_,kind,u,v,pw,ph,*_ in pads:
            # At the heater plug the center slot lies between two resistor bodies.
            # Screen its real bounds independently instead of widening it to the housing.
            if kind=='milling' and ref!='J1108':
                extra=max(0.,abs(v)+ph/2+.5-(b-t)/2)
                b+=extra
                t-=extra
        # M3 support head, lead clearance and handling reserve.
        if ref.startswith('H'):
            l=t=-4.25
            r=b=4.25
            pads=[('',ref+'_metal','return',0,0,8.5,8.5,4.25,3.2,3.2)]
        # Reserve room for each exposed-pad package escape. Preserve the package pivot.
        if ref in ('U3','U210') and tag=='power':
            w,h=(3.0,2.1) if ref=='U3' else (4.55,4.55)
            l,t,r,b=-w,-h,w,h
        if ref=='NT630':
            l-=.4
            r+=.4
            t-=.4
            b+=.4
        parts[ref]=dict(size=(r-l,b-t),pivot=(-cx,-cy),pads=pads,group=q['pages'][ref],
                        part=obj,smd=all(z[8]==0 for z in pads))
    return parts,config,classes


def drawing(parts,centers):
    assert set(parts)==set(centers)
    result={}
    for r,(x,y,a) in centers.items():
        dx,dy=rot(*parts[r]['pivot'],a)
        result[r]=[round(x+dx,5),round(y+dy,5),int(a)]
    return result


def placed(item,at):
    x,y,a=at
    for num,net,level,u,v,w,h,rad,dx,dy in item['pads']:
        u,v=rot(u,v,a)
        if a%180:w,h=h,w
        yield num,net,level,round(x+u,6),round(y+v,6),w,h,rad,dx,dy


def rect(item,at):
    x,y,a=at
    w,h=item['size']
    if a%180:w,h=h,w
    return x-w/2,y-h/2,x+w/2,y+h/2
