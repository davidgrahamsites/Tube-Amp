"""Read the two-pair KiCad trial. Keep its four added holes and both ground foils in the solve."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from copy import deepcopy
from shapely import box,union_all
import split_stack as single
import anode
import film_trial
from split_stack import mesh,read,E,sha,finish,load_board,solid,Problem,TRIALS,pcb


def verify(folder,variant='both'):
    assert variant in ('both','film')
    where=folder/f'main-{variant}.kicad_pcb'
    d=read(where.with_suffix('.json'))
    assert sha(where)==d['pcb'] and sha(where.with_suffix('.kicad_sch'))==d['schematic']
    assert d['source']==sha(pcb('main')) and d['rules']==sha(pcb('main','.kicad_dru'))
    assert d['ref']==anode.NEW and d['component']==anode.PART
    assert d['new_y_mm']==list(anode.PADS) and d['cathode_y_mm']==list(anode.cathode.PADS)
    for mod in (anode,anode.cathode,anode.check):
        path=Path(mod.__file__)
        assert d['inputs'][path.name]==sha(path)
    assert ('film_y_mm' in d)==(variant=='film')
    if variant=='film':
        assert d['inputs']['film_trial.py']==sha(Path(film_trial.__file__))
        assert d['film_y_mm']==film_trial.FILM_Y
    assert not any(d['native'].values()) and not d['release']
    return where,d


def geometry(board,record):
    geo,rows=single.axes(board,record['cathode_y_mm'])
    q=deepcopy(geo['parts']['R21'])
    rows['R21']=deepcopy(q)
    y=record['new_y_mm'][1]
    q['origin'][1]=y
    q['box'][1],q['box'][3]=y-2.395,y+2.395
    for item in q['pads']:item[3]=y
    rows[anode.NEW]=q
    for ref in ('R21',anode.NEW):
        for pad in rows[ref]['pads']:
            _,net,x,y,*_=pad
            v,=[t for t in board.pads() if t.kind=='thru_hole' and t.net==net and
                abs(t.geom.centroid.x-x)<.001 and abs(t.geom.centroid.y-y)<.001]
            assert abs(v.geom.bounds[2]-x-.9)<.002
    if 'film_y_mm'in record:
        film=deepcopy(geo['parts']['C141'])
        shift=record['film_y_mm']-film['origin'][1]
        assert abs(shift+1.8)<1.e-6
        film['origin'][1]=record['film_y_mm']
        for j in [1,3]:film['box'][j]+=shift
        for pad in film['pads']:
            pad[3]+=shift
            _,net,x,y,*_=pad
            v,=[t for t in board.pads() if t.kind=='thru_hole' and t.net==net and
                abs(t.geom.centroid.x-x)<.001 and abs(t.geom.centroid.y-y)<.001]
            assert abs(v.geom.bounds[2]-x-1.15)<.002
        rows['C141']=film
    geo['parts'].update(rows)
    geo['pcb_hash']=record['pcb']
    return geo,rows


def compare(board):
    orig=finish(mesh.actual('main'))
    assert board.stackup==orig.stackup and len(board.pads())==len(orig.pads())+4
    assert len(board.tracks)==len(orig.tracks)+4 and len(orig.vias)==len(board.vias)
    assert set(t.net for t in board.tracks)==set(t.net for t in orig.tracks)
    region=union_all([box(203,24,257,71),box(204,82,248,109)])
    def plane(b,name):
        return union_all([z.fills[name] for z in b.zones if z.net=='GND' and name in z.fills])
    changes={}
    for s in read(E/'main-audit.json')['planes']:
        name=s['layer']
        left=plane(orig,name)
        right=plane(board,name)
        delta=left.symmetric_difference(right)
        outside=delta.difference(region).area
        assert abs(left.area-s['filled_mm2'])<.01
        print('plate_stack.py',name,left.area-right.area,left.geom_type,right.geom_type,outside,flush=True)
        assert right.geom_type==left.geom_type=='Polygon' and outside<.01 and not right.is_empty
        changes[name]=dict(components=1,lost_mm2=left.area-right.area,
            altered_mm2=delta.area,outside_mm2=outside,filled_mm2=right.area)
    return changes


def thermal(folder,h,mode,variant='both'):
    path,record=verify(folder,variant)
    b=finish(load_board(path))
    change=compare(b)
    geo,rows=geometry(b,record)
    all_areas={layer:sum(g.area for z in b.zones for k,g in z.fills.items() if k==layer)
               for layer in b.copper_layers}
    def local(p):
        if p.name=='main-geometry.json':return geo
        if p.name=='main-audit.json':
            return {'planes':[dict(layer=k,filled_mm2=v) for k,v in all_areas.items() if v>0]}
        raise ValueError(p)
    def trial(tag):
        assert tag=='main'
        return path
    with TemporaryDirectory(dir=folder) as temp,patch.object(mesh,'pcb',trial),patch.object(mesh,'read',local),\
         patch.object(mesh,'actual',lambda tag:load_board(path)),patch.object(mesh,'H',(h,)):
        stats=mesh.build('main',Path(temp))
        grid=mesh.load(Path(temp),'main',h)
    assert stats['plate_count']==read(E/'thermal-stack.json')['boards']['main']['plate_count']+4
    stats.update(plane_change=change)
    def isolate(work,tag,step):
        assert h==step
        return grid if tag=='main' else mesh.load(work,tag,step)
    def retarget(path):
        doc=read(path)
        if path.name=='main-geometry.json' and variant=='film':
            doc['parts']['C141']=rows['C141']
        return doc
    with patch.object(solid,'load',isolate),patch.object(solid,'read',retarget):
        p=Problem(folder,h,TRIALS[mode])
    return p,stats,rows
