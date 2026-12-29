"""Rasterize the actual board, drilled openings, filled copper and plated walls."""
from collections import defaultdict
from pathlib import Path
import json,sys
import numpy as np
from shapely import Point,union_all
from shapely.affinity import translate
from sources import W,L,HERE,E,PCB,read,write,sha,OFF
sys.path.insert(0,str(L/'heat'))
import mesh,solid
from adapter import load_board,version

H=.5
STEPS=25
OUT=E/'layers.json'


def geometry(b):
    def local(g):return translate(g,xoff=-90,yoff=-65)
    holes=[]
    plated=[]
    traces=defaultdict(list)
    for pad in list(b.pads())+b.vias:
        if pad.drill:
            holes.append(Point(pad.x,pad.y).buffer(pad.drill/2,quad_segs=32))
            if getattr(pad,'kind',None)!='np_thru_hole':plated.append((pad.x-90,pad.y-65,pad.drill))
        if getattr(pad,'kind',None)=='np_thru_hole':continue
        for layer in pad.layers:traces[layer].append(pad.geom)
    assert len(plated)==540 and len(holes)==544
    for t in b.tracks+b.arcs:traces[t.layer].append(t.geom)
    for z in b.zones:
        for name,p in z.fills.items():traces[name].append(p)
    assert set(traces)==set(b.copper_layers)
    core=b.edge.difference(union_all(holes))
    layers=[local(union_all(traces[layer]).intersection(core))for layer in b.copper_layers]
    assert all(p.is_valid and 0<p.area<core.area for p in layers)
    assert abs(layers[1].area-layers[-2].area)<1.e-5
    return local(core),layers,plated


def physical():
    b=load_board(PCB)
    assert not b.stackup.defaults_used and not b.warnings
    assert len(b.copper_layers)==8 and len(b.tracks)==1857 and len(b.vias)==500
    return b


def sample():
    assert H==STEPS*mesh.PIXEL
    board=physical()
    core,layers,plate=geometry(board)
    assert core.bounds==(0.,0.,108.,64.)
    foil=np.array([p.thickness_mm for p in board.stackup.copper])
    z=np.array([p.z_mm for p in board.stackup.copper])
    d=-np.diff(np.r_[1.6,(z[1:]+z[:-1])*.5,0.])
    np.testing.assert_allclose(foil,[.07]+[.035]*6+[.07],rtol=0,atol=1.e-8)
    assert min(-np.diff(z))>.1 and np.all(d>foil)and abs(d.sum()-1.6)<1.e-10
    grid=mesh.Grid(0,0,mesh.PIXEL,216*STEPS,128*STEPS)
    fill,x,y=mesh.sample(core,grid,STEPS)
    a,fx,fy=map(np.stack,zip(*(mesh.sample(p,grid,STEPS)for p in layers),strict=True))
    walls=mesh.walls(plate,fill>0,H)
    assert np.max(a-fill[None,:,:])<.001
    area=sum(np.pi*(v*mesh.P-mesh.P**2)for _,_,v in plate)
    assert abs(area-walls.sum())<1.e-8
    evidence=dict(files=sources(),board_material_mm2=core.area,wall_mm=mesh.P,plated=len(plate),
        raster_pitch_mm=mesh.PIXEL,step_mm=H,centers_mm=z.tolist(),foil_mm=foil.tolist(),
        foil_mm2=[p.area for p in layers],mesh_foil_mm2=(np.sum(a,axis=(1,2))*H*H).tolist(),
        wall_mm2=walls.sum(),nodes=int((fill>0).sum()*len(z)),**OFF)
    return dict(fill=fill,x=x,y=y,layers=a,fx=fx,fy=fy,walls=walls,z=z,d=d,h=H,foil=foil),evidence


def sources():
    return {**{str(p.relative_to(W)):sha(p)for p in (Path(mesh.__file__),Path(solid.__file__),
            Path(__file__),PCB)},'loopviz':version()}


def load(work):
    location=work/'carrier-g/grid.npz'
    stamp=read(OUT)
    assert stamp['files']==sources()and stamp['cache_hash']==sha(location)
    with np.load(location,allow_pickle=False)as f:spec={n:f[n]for n in f.files}
    assert int(8*(spec['fill']>0).sum())==stamp['nodes']
    np.testing.assert_allclose(spec['layers'].sum(axis=(1,2))*H**2,stamp['mesh_foil_mm2'],rtol=1.e-10)
    return spec


if __name__=='__main__':
    assert __debug__
    work=Path(sys.argv[1])
    if '--check'not in sys.argv:
        spec,report=sample()
        file=work/'carrier-g/grid.npz'
        np.savez_compressed(file,**spec)
        write(OUT,dict(report,cache_hash=sha(file)),False)
    result=load(work)
    print('stack_case.py',read(OUT)['nodes'],result['layers'].shape,result['walls'].sum(),flush=True)
