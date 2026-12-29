"""Rebuild the Main heat grid from the trial's drilled board, including both pairs of resistor leads."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from shapely import box,union_all
import sys
import numpy as np
import mesh
from adapter import load_board
from mesh import read,sha,E,pcb,finish
import solid
from evaluate import Problem
from runs import TRIALS
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native'))
import split_cell as design


def verify(folder):
    path=folder/'main-split.kicad_pcb'
    data=read(path.with_suffix('.json'))
    assert data['ref']==design.NEW and data['component']==design.PART
    assert not any(data['native'].values()) and data['source']==sha(pcb('main'))
    assert sha(path)==data['pcb'] and sha(path.with_suffix('.kicad_sch'))==data['schematic']
    assert data['inputs']['split_cell.py']==sha(Path(design.__file__))
    assert data['rules']==sha(pcb('main','.kicad_dru'))
    return path,data


def axes(board,ys):
    geo=read(E/'main-geometry.json')
    ref=geo['parts']['R22']
    rows={}
    assert len(ys)==2 and design.NEW not in geo['parts']
    for r,y in zip(('R22',design.NEW),ys):
        q=deepcopy(ref)
        a=q['origin']
        a[1]=y
        q['box'][1]=y-2.395
        q['box'][3]=y+2.395
        for pad in q['pads']:
            pad[3]=y
            net,x=pad[1:3]
            matches=[t for t in board.pads() if t.kind=='thru_hole' and
                     t.net==net and abs(t.geom.centroid.x-x)<.001 and abs(t.geom.centroid.y-y)<.001]
            assert len(matches)==1 and abs(matches[0].geom.bounds[2]-x-.9)<.002,(r,net,x,y)
        rows[r]=q
    geo['parts'].update(rows)
    return geo,rows


def stack(folder,h):
    path,record=verify(folder)
    b=finish(load_board(path))
    native=finish(mesh.actual('main'))
    assert b.stackup==native.stackup and len(b.pads())==len(native.pads())+2
    assert len(b.vias)==len(native.vias) and len(b.tracks)==len(native.tracks)+2
    assert {z.net for z in b.zones}=={'GND','DR_CF','B_PRE'}
    assert set(t.net for t in b.tracks)==set(t.net for t in native.tracks)
    geo,rows=axes(b,record['new_y_mm'])
    geo['pcb_hash']=sha(path)
    base=read(E/'main-audit.json')['planes']
    areas={name:sum(g.area for z in b.zones for layer,g in z.fills.items() if layer==name)for name in b.copper_layers}
    delta={}
    # A second high-voltage hole needs a second clearance in both planes.
    # Check where the cut changed and whether it broke either connected plane.
    def ground(board,layer):
        return union_all([z.fills[layer]for z in board.zones if z.net=='GND' and layer in z.fills])
    for r in base:
        name=r['layer']
        a=ground(native,name)
        c=ground(b,name)
        assert abs(a.area-r['filled_mm2'])<.01
        diff=a.symmetric_difference(c)
        # The new clearance joins the gap at R142. Retain its complete footprint.
        region=box(209.,42.,251.,71.)
        components=lambda g:len(list(g.geoms)) if hasattr(g,'geoms') else 1
        print('split_stack.py',name,a.area-c.area,diff.bounds,components(a),components(c),flush=True)
        assert not c.is_empty and components(a)==components(c)
        assert diff.difference(region).area<.01 and abs(c.area-areas[name])<.01
        delta[name]=dict(net_reduction_mm2=a.area-c.area,changed_area_mm2=diff.area,
             screen_mm=region.bounds,cut_envelope_mm=diff.intersection(region).buffer(-.001).buffer(.001).bounds,components=components(c),outside_change_mm2=diff.difference(region).area)
    def local(p):
        if p.name=='main-geometry.json':return geo
        if p.name=='main-audit.json':
            return {'planes':[dict(layer=k,filled_mm2=v)for k,v in areas.items() if v>0]}
        raise ValueError(p)
    def trial(tag):
        assert tag=='main'
        return path
    # Use an isolated mesh cache. Preserve the input key used by the reference grid.
    with TemporaryDirectory(dir=folder) as work,patch.object(mesh,'pcb',trial),patch.object(mesh,'read',local),\
         patch.object(mesh,'actual',lambda tag:load_board(path)),patch.object(mesh,'H',(h,)):
        stats=mesh.build('main',Path(work))
        grid=mesh.load(Path(work),'main',h)
    assert stats['plate_count']==read(E/'thermal-stack.json')['boards']['main']['plate_count']+2
    stats.update(plane_change=delta)
    return grid,stats,rows


def thermal(folder,h,mode='target'):
    new,stats,rows=stack(folder,h)
    def load(work,tag,step):
        assert step==h
        if tag=='main':return new
        return mesh.load(work,tag,step)
    # Keep the original two-terminal source until the axial solve replaces it.
    with patch.object(solid,'load',load):
        p=Problem(folder,h,TRIALS[mode])
    return p,stats,rows
