"""Rebuild all eight foils and every drilled or routed opening in the new Power drawing."""
from contextlib import contextmanager
from unittest.mock import patch
from math import pi
from shapely import Polygon
import numpy as np
from film_source import *
import power_material as prior
from power_material import mesh,load_board,version
STACK=E/'stack.json'


def manifest():
    part,record=inspect()
    audit=read(AUDIT)
    geometry=read(GEOMETRY)
    assert geometry['pcb_hash']==audit['pcb_hash']==sha(TARGET)
    assert all(sha(L/k)==v for k,v in audit['inputs'].items())
    assert geometry['audit_hash']==sha(PROJECT)
    assert audit['vias']==part['vias'][1]
    paths=[PROJECT,PINS,GEOMETRY,AUDIT,Path(__file__),Path(mesh.__file__),HERE/'film_source.py',
        L/'current/adapter.py',L/'current/tie.py',prior.FILE]
    return dict(inputs={str(p.relative_to(L)):sha(p)for p in paths},
        revision=version(),pcb_hash=sha(TARGET),prior=sha(PRE),**HOLD)


@contextmanager
def mapped():
    raw=mesh.geometry
    def board(name):
        assert name=='power'
        return TARGET
    def geometry(name,source):
        def cut(points):
            outer=Polygon(points)
            assert len(source.edge.interiors)==17 and source.edge.exterior.equals(outer.exterior)
            assert all(Polygon(r).is_valid and Polygon(r).area>0 for r in source.edge.interiors)
            return source.edge
        with patch.object(mesh,'Polygon',cut):return raw(name,source)
    with patch.multiple(mesh,E=E,pcb=board,actual=lambda tag:load_board(board(tag)),geometry=geometry):
        yield


def build(folder):
    folder.mkdir(parents=True,exist_ok=True)
    original=manifest()
    old=read(prior.FILE)['stats']
    a,b=map(load_board,(PRE,TARGET))
    assert old['pcb_hash']==sha(PRE)
    assert a.stackup==b.stackup and not b.warnings and not b.stackup.defaults_used
    assert len(a.edge.interiors)==2 and len(b.edge.interiors)==17
    bores=lambda d:sorted((k.kind,tuple(sorted(k.size)))for k in d.pads())
    assert bores(a)==bores(b)
    with mapped():stats=mesh.build('power',folder)
    lost=old['net_area_mm2']-stats['net_area_mm2']
    wall=lambda q:sum(pi*v.drill**2/4 for v in q.vias)
    predicted=a.edge.area-b.edge.area+wall(b)-wall(a)
    assert abs(lost-predicted)<.005,(lost,predicted)
    assert stats['plate_count']==old['plate_count']+len(b.vias)-len(a.vias)
    assert all(old[k]==stats[k]for k in ('outline_box_mm','foil_mm','center_z_mm'))
    assert manifest()==original
    data=dict(**original,stats=stats,area_lost_mm2=lost,expected_loss_mm2=predicted,
        cuts_mm2=[Polygon(r).area for r in b.edge.interiors],
        delta_mm2={k:v-old['layer_area_mm2'][k]for k,v in stats['layer_area_mm2'].items()},
        arrays={p.name:sha(p)for h in mesh.H for p in [mesh.path(folder,'power',h)]})
    publish(STACK,data,False)


def validate(folder):
    rec=read(STACK)
    assert all(rec[k]==v for k,v in manifest().items())
    assert len(rec['cuts_mm2'])==17
    with mapped():
        assert mesh.stamp('power')==rec['stats']['key']
        for h in mesh.H:
            f=mesh.path(folder,'power',h)
            assert rec['arrays'][f.name]==sha(f)
    return rec


if __name__=='__main__':
    assert __debug__
    folder=Path(sys.argv[1])/'board/film'
    if '--check'not in sys.argv:build(folder)
    doc=validate(folder)
    print('film_material.py',doc['pcb_hash'][:12],doc['area_lost_mm2'],doc['stats']['plate_count'],flush=True)
