"""Rasterize the issued 4-layer carrier. Reuse the amplifier's face and via conduction models."""
import sys
from pathlib import Path
from unittest.mock import patch
from collections import defaultdict
import json
import numpy as np
from shapely import Point,union_all
from shapely.affinity import translate
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'current'))
import cables as c
from cables import BOARD,E,sha,read
sys.path.insert(0,str(HERE.parent.parent/'revision-b-layout/heat'))
import mesh,solid

H=(1.,.5,.25,.125)
PIXEL=.0125


def geometry(b):
    def local(geo):return translate(geo,xoff=-90,yoff=-65)
    holes=[]
    plated=[]
    paths=defaultdict(list)
    for p in list(b.pads())+b.vias:
        if p.drill:
            x,y=p.x-90,p.y-65
            holes.append(Point(x,y).buffer(p.drill/2,quad_segs=32))
            if p.layers:plated.append((x,y,p.drill))
        for k in p.layers:paths[k].append(p.geom)
    for t in b.tracks:paths[t.layer].append(t.geom)
    for z in b.zones:
        for k,g in z.fills.items():paths[k].append(g)
    core=local(b.edge).difference(union_all(holes))
    layers=[local(union_all(paths[k])).intersection(core) for k in b.copper_layers]
    assert len(plated)==83 and len(holes)==87 and core.bounds==(0.,0.,108.,64.)
    # Bound copper by its actual pads and by the net board area. Trace-width sensitivity changes the top area.
    assert core.is_valid and all(p.is_valid and 0<p.area<core.area for p in layers)
    for name,p in zip(b.copper_layers,layers,strict=True):
        lands=local(union_all([q.geom for q in b.pads()if name in q.layers])).intersection(core)
        assert lands.difference(p).area<1.e-6 and p.area>lands.area
    assert abs(layers[1].area-layers[3].area)<1.e-7
    return core,layers,plated


def source():
    return {p.name:sha(p)for p in map(Path,[__file__,mesh.__file__,solid.__file__,c.geom.__file__,c.__file__,BOARD])}


def file(folder,thin,h):
    return folder/'carrier-thermal'/('grid-'+('thin'if thin else 'nominal')+f'-{h:g}.npz')


def load(folder,thin,h):
    with np.load(file(folder,thin,h),allow_pickle=False)as a:
        assert json.loads(str(a['key']))==source()
        return {k:a[k] for k in a.files if k!='key'}


def make(folder,thin,check):
    b,_,_=c.build(thin)
    core,layers,plate=geometry(b)
    foil=np.array([v.thickness_mm for v in b.stackup.copper])
    z=np.array([v.z_mm for v in b.stackup.copper])
    d=-np.diff(np.r_[1.6,(z[1:]+z[:-1])*.5,0.])
    assert min(-np.diff(z))>.1 and np.all(d>foil) and abs(d.sum()-1.6)<1.e-12
    doc=dict(inputs=source(),thin=thin,wall_mm=mesh.P,pixel_mm=PIXEL,core_mm2=core.area,
       plated=len(plate),foil_mm=foil.tolist(),layers_mm2=[v.area for v in layers],
       centers_mm=z.tolist(),grid={},hardware_verified=False,release=False)
    grid=mesh.Grid(0,0,PIXEL,round(108/PIXEL),round(64/PIXEL))
    for h in H:
        n=round(h/PIXEL)
        assert h==n*PIXEL
        with patch.object(mesh,'PIXEL',PIXEL):
            fill,x,y=mesh.sample(core,grid,n)
            a,fx,fy=map(np.stack,zip(*(mesh.sample(p,grid,n)for p in layers),strict=True))
            walls=mesh.walls(plate,fill>0,h)
        assert np.max(a-fill[None,:,:])<.001
        stats=dict(nodes=int(4*np.sum(fill>0)),wall_mm2=float(walls.sum()),area_mm2=float(fill.sum()*h*h),
                   foil_mm2=(a.sum(axis=(1,2))*h*h).tolist())
        doc['grid'][str(h)]=stats
        target=file(folder,thin,h)
        target.parent.mkdir(parents=True,exist_ok=True)
        args=dict(fill=fill,x=x,y=y,layers=a,fx=fx,fy=fy,walls=walls,z=z,d=d,h=h,foil=foil)
        if check:
            data=load(folder,thin,h)
            for k,v in args.items():np.testing.assert_allclose(v,data[k],atol=1.e-14,rtol=1.e-13)
        else:np.savez_compressed(target,key=json.dumps(source()),**args)
        print('material.py',thin,h,stats['nodes'],stats['wall_mm2'],flush=True)
    out=E/('material-'+('thin' if thin else 'nominal')+'.json')
    if check:assert read(out)==doc
    else:out.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':make(Path(sys.argv[1]),'--thin'in sys.argv,'--check'in sys.argv)
