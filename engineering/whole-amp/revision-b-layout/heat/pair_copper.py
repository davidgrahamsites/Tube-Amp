"""Verify the added Main supply copper against the R22-only trial. Hold all other metal fixed."""
from pathlib import Path
from unittest.mock import patch
import sys
from shapely import Polygon,box,union_all
import spread_cap
from spreader import sha,read,E,variant,geometry,load_board,finish,signatures,pcb,dump

HERE=Path(__file__).resolve().parent
FILE=HERE.parent/'native/pair_relief.py'
PRE='B_PRE'


def plane(board,key,name):
    return union_all([v for q in board.zones if q.net==key for k,v in q.fills.items() if k==name])


def shapes(poly):
    sections=list(poly.geoms) if poly.geom_type=='MultiPolygon' else [poly]
    return [[list(r.coords) for r in (v.exterior,*v.interiors)] for v in sections]


def coupling(a,b,core):
    where=box(229.,89.,240.,100.)
    with patch.object(spread_cap,'REGION',where),patch.object(spread_cap,'DR',PRE):
        old,new=map(lambda v:spread_cap.layers(v,core),(a,b))
        nominal={}
        for k in a.copper_layers:
            one=old[k].get(PRE,Polygon())
            other=new[k].get(PRE,Polygon())
            assert one.difference(other).area<1.e-7
            extra=other.difference(one)
            if extra.area>1.e-6:
                assert k in ('F.Cu','B.Cu') and where.contains(extra)
                nominal[k]=float(extra.area)
        assert len(nominal)==2
        estimates=[]
        for er in spread_cap.MATERIAL:
            x,_=spread_cap.caps(old,a.stackup.copper,er)
            y,_=spread_cap.caps(new,b.stackup.copper,er)
            diff={k:y[k]-x[k] for k in sorted(set(x)|set(y)) if abs(y[k]-x[k])>1.e-7}
            estimates.append(dict(er=er,change_pF=diff))
    return dict(nominal_extra_mm2=nominal,tests=estimates)


def trial(folder):
    first,ref=variant(folder,'surface')
    path=folder/'spread-pair.kicad_pcb'
    rec=read(path.with_suffix('.json'))
    assert rec['reader']==sha(FILE) and rec['base']==sha(pcb('main'))
    assert rec['surface']==ref['trial'] and rec['trial']==sha(path)
    assert rec['rules']==sha(pcb('main','.kicad_dru'))
    assert not any(rec['report'][k] for k in ('ignored_checks','schematic_parity','unconnected_items','violations'))
    a=finish(load_board(folder/'spread-surface.kicad_pcb'))
    b=finish(load_board(path))
    assert signatures(a)==signatures(b) and a.stackup==b.stackup
    assert {z.net for z in b.zones}=={PRE,'GND','DR_CF'}
    core,layers,_,_=geometry('main',a)
    diffs={n:{k:plane(a,n,k).symmetric_difference(plane(b,n,k)).area for k in a.copper_layers} for n in ['GND','DR_CF']}
    assert max(max(d.values()) for d in diffs.values())<.01
    changes={}
    overlay={}
    for obj in rec['pours']:
        k=obj['layer']
        z=list(a.copper_layers).index(k)
        p=plane(b,PRE,k).intersection(core)
        assert p.area>2. and box(*obj['box']).buffer(.002).covers(p)
        other=[(a.net,a.geom) for a in b.tracks+b.arcs if a.layer==k and a.net!=PRE]
        other.extend((a.net,a.geom) for a in b.vias+b.pads() if k in a.layers and a.net!=PRE)
        other.extend((q.net,q.fills[k]) for q in b.zones if k in q.fills and q.net!=PRE)
        distance,name=min((p.distance(poly),str(n)) for n,poly in other if not poly.is_empty)
        assert distance>=obj['clearance']-.01 and name!=PRE,(distance,name)
        keep=layers[z]
        extra=p.difference(keep)
        assert extra.area>2 and extra.distance(plane(b,'DR_CF',k))>20.
        changes[z]=keep,keep.union(p),extra.bounds
        r=ref['change'][k]
        overlay[k]=dict(layer=z,nearest_name=name,clearance_mm=float(distance),
                    r21_mm2=extra.area,r22_mm2=r['additional_mm2'],additional_mm2=extra.area+r['additional_mm2'],
                    outlines_mm=shapes(extra)+r['outlines_mm'])
    info=coupling(a,b,core)
    rec.update(change=overlay,coupling=info,old_foil_difference_mm2=diffs,
               reference='R22 surface plus two R21 supply patches. Do not use as insulation evidence.',
               inputs={p.name:sha(p) for p in [FILE,Path(__file__),HERE/'spreader.py',HERE/'spread_cap.py',E/'main-geometry.json']})
    return first,changes,rec


if __name__=='__main__':
    a,b,d=trial(Path(sys.argv[1]))
    print('pair_copper.py',[(k,r['nearest_name'],r['clearance_mm'],r['r21_mm2']) for k,r in d['change'].items()])
    print(d['coupling'])
    dump(E/'r21-pair.json',d)
