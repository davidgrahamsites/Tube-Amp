"""Extract board material from the KiCad copper stack. Lengths are in mm in this adapter."""
from collections import defaultdict
import hashlib
import math
from pathlib import Path
import sys
import numpy as np
from shapely import Point,Polygon,LineString,union_all
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'current'))
from adapter import E,sha,read,dump,pcb,version,actual,finish,ROOT
from tie import strip
from loopviz.solver.raster import Grid,coverage

TAGS=('main','power','reverb')
H=(2.,1.,.5)
P=.015
PIXEL=.02


def geometry(tag,b):
    geo=read(E/(tag+'-geometry.json'))
    assert geo['pcb_hash']==sha(pcb(tag))
    outline=Polygon(geo['outline'])
    assert outline.is_valid and outline.bounds[:2]==(0,0)
    assert b.edge is not None and b.edge.symmetric_difference(outline).area<.005
    holes=[]
    plated=[]
    for f in geo['parts'].values():
        for num,_,x,y,_,_,_,sx,sy,_ in f['pads']:
            if sx==sy==0:continue
            if abs(sx-sy)<1.e-7:
                holes.append(Point(x,y).buffer(sx/2,quad_segs=32))
            else:
                dx=max(0,sx-sy)/2
                dy=max(0,sy-sx)/2
                holes.append(LineString([(x-dx,y-dy),(x+dx,y+dy)]).buffer(min(sx,sy)/2,quad_segs=32))
            if num:
                assert sx==sy
                plated.append((x,y,sx))
    for v in b.vias:
        holes.append(Point(v.x,v.y).buffer(v.drill/2,quad_segs=32))
        plated.append((v.x,v.y,v.drill))
    assert len(plated)==len(b.vias)+sum(p.kind=='thru_hole' for p in b.pads())
    core=outline.difference(union_all(holes))
    area=defaultdict(list)
    for p in b.pads()+b.vias:
        if getattr(p,'kind',None)=='np_thru_hole':continue
        for name in p.layers:area[name].append(p.geom)
    for t in b.tracks+b.arcs:area[t.layer].append(t.geom)
    if tag=='reverb':area['F.Cu'].append(strip(b).geom)
    zones={}
    for z in b.zones:
        for k,v in z.fills.items():
            area[k].append(v)
            zones[k]=zones.get(k,0)+v.area
    saved=read(E/(tag+'-audit.json'))['planes']
    for q in saved:
        assert abs(zones[q['layer']]-q['filled_mm2'])<max(1.,q['filled_mm2']*.001),(q,zones)
    assert set(area)==set(b.copper_layers)
    layers=[union_all(area[k]).intersection(core) for k in b.copper_layers]
    return core,layers,plated,outline.bounds[2:]


def edges(a,n):
    # Aggregate a fine bitmap. Count only lanes with metal on both sides of the common face.
    ny,nx=a.shape[0]//n,a.shape[1]//n
    mask=a.reshape(ny,n,nx,n)
    fill=mask.mean(axis=(1,3))
    east=(mask[:,:,:-1,-1]&mask[:,:,1:,0]).mean(axis=1)
    south=(mask[:-1,-1,:,:]&mask[1:,0,:,:]).mean(axis=2)
    return fill,east,south


def sample(poly,grid,n):
    # Restrict allocations to 12 mm strips. Retain the sample pair across each strip boundary.
    fills=[]
    across=[]
    down=[]
    last=None
    size=n*round(12/(n*PIXEL))
    for i in range(0,grid.ny,size):
        z=Grid(0,i*PIXEL,PIXEL,grid.nx,min(grid.ny-i,size))
        a=coverage(poly,z,1)>.5
        f,c,d=edges(a,n)
        fills.append(f)
        across.append(c)
        if last is not None:down.append((last&a[0]).reshape(1,-1,n).mean(axis=2))
        down.append(d)
        last=a[-1].copy()
    fill,x,y=map(np.vstack,(fills,across,down))
    assert abs(fill.sum()*(n*PIXEL)**2-poly.area)<max(1.5,.015*poly.area),(poly.area,fill.sum()*(n*PIXEL)**2)
    return fill,x,y


def walls(plate,keep,h):
    # Spread each round wall over its perimeter. No solder or lead credit.
    result=np.zeros(keep.shape)
    angle=2*np.pi*(np.arange(64)+.5)/64
    for x,y,d in plate:
        r=d/2+PIXEL*.8
        j=((x+r*np.cos(angle))/h).astype(int)
        i=((y+r*np.sin(angle))/h).astype(int)
        active=keep[i,j]
        assert active.any(),(x,y,d)
        np.add.at(result,(i[active],j[active]),math.pi*(d*P-P*P)/sum(active))
    assert abs(result.sum()-sum(math.pi*(d*P-P*P) for x,y,d in plate))<1.e-8
    return result


def path(folder,tag,h):
    return folder/f'tray-copper-{tag}-{h:g}.npz'


def stamp(tag):
    q=[Path(__file__),ROOT/'adapter.py',ROOT/'tie.py',pcb(tag),E/(tag+'-geometry.json'),E/(tag+'-audit.json')]
    return hashlib.sha256(''.join(map(sha,q)).encode()).hexdigest()


def build(tag,folder):
    b=finish(actual(tag))
    core,planes,plate,(width,height)=geometry(tag,b)
    cu=b.stackup.copper
    z=np.array([v.z_mm for v in cu])
    t=np.array([v.thickness_mm for v in cu])
    assert min(-np.diff(z))>.05 and max(z)<=1.6 and min(z)>=0.
    d=-np.diff(np.r_[1.6,(z[1:]+z[:-1])/2,0.])
    assert abs(d.sum()-1.6)<1.e-7 and (d>t).all()
    ident=stamp(tag)
    record=dict(pcb_hash=sha(pcb(tag)),key=ident,grid={},plate_count=len(plate),
        net_area_mm2=core.area,layer_area_mm2={q.name:p.area for q,p in zip(cu,planes,strict=True)},
        foil_mm=t.tolist(),center_z_mm=z.tolist(),outline_box_mm=[width,height])
    for h in H:
        n=round(h/PIXEL)
        assert n*PIXEL==h
        ny,nx=math.ceil(height/h),math.ceil(width/h)
        grid=Grid(0,0,PIXEL,nx*n,ny*n)
        fill,x,y=sample(core,grid,n)
        layers,fx,fy=map(np.stack,zip(*(sample(p,grid,n) for p in planes),strict=True))
        vias=walls(plate,fill>0,h)
        assert np.amax(layers-fill[None,:,:])<.012
        stats=dict(active_cells=int((fill>0).sum()),foil_nodes=int((fill>0).sum()*len(z)),
            hole_wall_mm2=float(vias.sum()),net_area_mm2=float(fill.sum()*h*h),
            foil_area_mm2=(layers.sum(axis=(1,2))*h*h).tolist())
        record['grid'][str(h)]=stats
        print('mesh.py',tag,h,stats['active_cells'],stats['foil_nodes'],stats['hole_wall_mm2'],flush=True)
        np.savez_compressed(path(folder,tag,h),key=ident,fill=fill,x=x,y=y,layers=layers,fx=fx,fy=fy,
                walls=vias,foil=t,z=z,d=d,h=h)
    assert stamp(tag)==ident
    return record


def load(folder,tag,h):
    with np.load(path(folder,tag,h)) as src:
        assert str(src['key'])==stamp(tag)
        return {k:src[k] for k in src if k!='key'}


if __name__=='__main__':
    target=Path(sys.argv[1])
    revision=version()
    result={tag:build(tag,target) for tag in TAGS}
    dump(E/'thermal-stack.json',dict(boards=result,adapter=revision,pixel_mm=PIXEL,
         wall_mm=P,edge_steps=list(H),hardware_verified=False,release=False))
