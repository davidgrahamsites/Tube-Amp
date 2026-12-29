"""Compare KiCad fill trials on the original board model. Keep all electrical losses fixed."""
from pathlib import Path
from unittest.mock import patch
from math import ceil,floor
import gc
import sys
import numpy as np
from shapely import union_all,box
from mesh import geometry,actual,finish,read,sha,E,PIXEL,coverage,Grid,edges,load
from adapter import load_board,pcb,dump
from coupled import Problem,solve,inputs,TRIALS,DESIGNS,store,hashes,sources,sha_bytes
import solid
import flow_vectors
from scenarios import full


def signatures(b):
    return (sorted((t.net,t.start,t.end,t.layer,t.width) for t in b.tracks),
            sorted((q.x,q.y,q.drill,q.net) for q in b.vias),
            sorted((q.net or '',q.kind,q.geom.bounds) for q in b.pads()))


def variant(folder,kind):
    path=folder/f'spread-{kind}.kicad_pcb'
    rec=read(path.with_suffix('.json'))
    base=Path(__file__).resolve().parents[1]
    assert rec['version']==kind and rec['reader']==sha(base/'native/relief.py')
    assert rec['base']==sha(pcb('main')) and rec['trial']==sha(path)
    assert rec['rules']==sha(pcb('main','.kicad_dru'))
    assert not any(rec['report'][v] for v in ('ignored_checks','schematic_parity','unconnected_items','violations'))
    b=finish(actual('main'))
    test=finish(load_board(path))
    assert signatures(b)==signatures(test)
    assert b.stackup==test.stackup and list(b.copper_layers)==list(test.copper_layers)
    core,orig,_,_=geometry('main',b)
    def zones(board,key):
        return union_all([a for z in board.zones if z.net==key for a in z.fills.values()])
    def plane(board,key,layer):
        return union_all([a for z in board.zones if z.net==key for k,a in z.fills.items() if k==layer])
    diff={name:float(plane(b,'GND',name).symmetric_difference(plane(test,'GND',name)).area) for name in b.copper_layers}
    assert max(diff.values())<.01,diff
    assert {z.net for z in test.zones}=={'DR_CF','GND'}
    patchmap={}
    delta={}
    for q in rec['pours']:
        name=q['layer']
        j=list(b.copper_layers).index(name)
        fill=plane(test,'DR_CF',name).intersection(core)
        assert not fill.is_empty and box(*q['box']).buffer(.002).covers(fill),name
        old=orig[j]
        new=old.union(fill)
        more=new.difference(old)
        assert more.area>2
        patchmap[j]=(old,new,more.bounds)
        others=[t.geom for t in b.tracks if t.layer==name and t.net!='DR_CF']
        others.extend(p.geom for p in b.vias+b.pads() if name in p.layers and p.net!='DR_CF')
        distance=float(min(a.distance(fill) for a in others))
        assert distance>=q['clearance']-.01,(distance,q)
        live=[p.geom for p in b.vias+b.pads() if name in p.layers and p.net not in ('DR_CF','GND')]
        live.extend(t.geom for t in b.tracks if t.layer==name and t.net not in ('DR_CF','GND'))
        insulated=float(min(shape.distance(fill) for shape in live))
        if name in ('F.Cu','B.Cu'):assert insulated>8.1,(name,insulated)
        overlap={k:float(more.intersection(plane(b,'GND',k)).area) for k in b.copper_layers}
        polygons=list(more.geoms) if more.geom_type=='MultiPolygon' else [more]
        outlines=[[list(r.coords) for r in (g.exterior,*g.interiors)] for g in polygons]
        delta[name]=dict(layer=j,outlines_mm=outlines,additional_mm2=more.area,clearance_mm=distance,non_ground_mm=insulated,ground_overlaps_mm2=overlap)
    rec.update(change=delta,ground_difference_mm2=diff)
    return patchmap,rec


def local(poly,i,j,nx,ny,h,n):
    grid=Grid(j*h,i*h,PIXEL,nx*n,ny*n)
    return edges(coverage(poly,grid,1)>.5,n)


def change(spec,patchmap,h):
    n=round(h/PIXEL)
    delta={}
    for index,(old,new,bounds) in patchmap.items():
        x,y,w,z=bounds
        j,i=floor(x/h)-2,floor(y/h)-2
        nx,ny=ceil(w/h)-j+2,ceil(z/h)-i+2
        a=local(old,i,j,nx,ny,h,n)
        b=local(new,i,j,nx,ny,h,n)
        for key,f,g in zip(('layers','fx','fy'),a,b,strict=True):
            r=spec[key][index,i:i+f.shape[0],j:j+f.shape[1]]
            # A local raster origin can move a pixel on a polygon boundary.
            assert abs(r-f).max()<.045,(key,float(abs(r-f).max()))
            assert (f<=g+.00001).all()
            add=np.maximum(g-f,0.)
            assert not np.any(add[[0,-1],:]) and not np.any(add[:,[0,-1]])
            if key=='layers':
                delta[index]=float(add.sum()*h*h)
                assert abs(delta[index]-(new.area-old.area))<.12
            r[:]=np.minimum(r+add,1.)
    return delta


def study(folder,kind,h,idx,dev=False):
    patchmap,meta=variant(folder,kind)
    measured={}
    def trial(path,tag,step):
        q=load(path,tag,step)
        if tag=='main':measured.update(change(q,patchmap,step))
        return q
    with patch.object(solid,'load',trial):
        p=Problem(folder,h,TRIALS['target'],testing=dev)
    assert len(measured)==len(meta['pours'])
    s,_,source=inputs(folder,str(idx))
    files=sources()+[Path(__file__),Path(__file__).with_name('coupled.py'),Path(__file__).with_name('axial.py'),
                     Path(__file__).resolve().parents[1]/'native/relief.py',*source]
    before=hashes(files) if not dev else {}
    v,t=solve(p,s,DESIGNS['leads'])
    r=v['devices']['R22']
    print('spreader.py',kind,h,idx,measured,'body',r['body_C'],'pads',r['pad_C'],
          'board',v['board']['main']['peak_C'],flush=True)
    if not dev:
        assert hashes(files)==before
        v['heat_flow']=flow_vectors.result(p,t)
        v.update(hashes=before,bridge_input=sha_bytes(s.bridge),input=full(s),external=s.off,
           hardware_verified=False,release=False,
           change=meta,pixel_change_mm2=measured,scope='Heat only. Original currents and all other heat inputs held.')
        store(f'spread_{kind}-{h:g}-{idx}',v,p.contours(t))


if __name__=='__main__':
    folder=Path(sys.argv[1])
    for job in [s for s in sys.argv[2:] if not s.startswith('--')]:
        pitch,idx,kinds=job.split(':')
        for kind in kinds.split(','):
            study(folder,kind,float(pitch),int(idx),'--dev' in sys.argv)
            gc.collect()
