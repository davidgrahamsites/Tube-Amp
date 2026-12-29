"""Read only the checked Segment trials. Keep all native project files untouched."""
from pathlib import Path
import sys,json
from dataclasses import replace

D=Path(__file__).resolve().parent
L=D.parent
W=L.parent
B=L/'slot-budget'
sys.path.insert(0,str(B))
import variant as v
import reserve
import readback
from variant import p
import overlap

CACHE=p.CACHE
CANON=L/'boards-review'/p.NAME
PLAN=replace(v.TRIAL,h4_y=72.2,dx=.05)
SOURCE=L/'slot-review'/p.NAME
INPUTS=[W/'revision-b/early-discharge/compact-350.json',L/'fit/trial.json',
        W/'three-board-layout/chassis.json',W/'mechanical/fit-register.json']
SOURCES=[B/'reserve.py',B/'readback.py',B/'variant.py',B/'disk.json',
    v.E/'panel.py',v.E/'front.py',v.E/'slot_plan.py',v.E/'overlap.py',
    W/'revision-b/rules/spacing.py',*(L/'early-feed'/(k+'.py')
    for k in ('bend','center','channel','seat')), *INPUTS]


def load(file):
    return json.loads(file.read_bytes())


def save(doc,name,write):
    path=D/name
    result=readback.tidy(doc)
    if write:path.write_text(json.dumps(result,allow_nan=False,ensure_ascii=False,indent=1)+'\n')
    assert load(path)==result
    return result


def board_path(stage):
    if stage=='Seat' and CANON.is_file():return CANON
    assert stage in ('Bend','Center','Seat')
    stage_root=CACHE/('trial-'+stage)/'engineering/whole-amp/revision-b-layout/early-feed'
    report=load(stage_root/'drc.json')
    assert not any(report[k]for k in ('violations','unconnected_items','schematic_parity'))
    return stage_root/p.NAME


def board(path):
    digest=p.sha(path)
    b=p.load_board(path)
    assert not b.warnings and not b.arcs and not b.stackup.defaults_used
    assert b.edge.is_valid and all(z.fills for z in b.zones)
    assert tuple(b.copper_layers)==p.LAYERS
    assert digest==p.sha(path)
    return b,p.levels(path),list(p.features(b)),v.front.local(path)


def check_identity(path,data,stage):
    b,c,f,t=data
    assert c==p.levels(SOURCE)
    assert t['H4']['x']==3.70 and t['H4']['y']==(72.2 if stage=='Seat'else 71.90)
    expected={'R550':(62.86,47.62),'R551':(45.03,29.79),'R552':(27.57,16.14)}
    pads=v.pads(f)
    for ref,ends in expected.items():
        for k,x in enumerate(ends,1):
            q=pads[ref+'.'+str(k)]
            assert abs(q.core.x-x)<1.e-8 and q.core.y==70.04 and q.radius==.90
    assert all((round(pads[k].key[2],8),round(pads[k].key[3],8))==xy for k,xy in
        [('R17.1',(6.90,57.78)),('R17.2',(6.90,17.78))])
    hashes={suffix:p.sha(path.with_suffix(suffix))for suffix in ('.kicad_pcb','.kicad_dru','.kicad_pro')}
    assert all(hashes[k]==p.sha(SOURCE.with_suffix(k))for k in ('.kicad_dru','.kicad_pro'))
    identity=readback.edge_and_zones(path,PLAN)
    assert len(identity['local_fill_exclusions'])==24
    return hashes,identity


def track_data(parts):
    def track(net,layer,start,end):
        row,=[q for q in parts if q.kind=='track'and q.net==net and q.layers==(layer,)
              and set(q.core.coords)=={start,end}]
        return dict(net=net,layer=layer,start=start,end=end,width=row.radius*2,
                    length=row.core.length)
    feed=[(21.75,9.25),(14.385,16.615),(14.385,58.),(13.4,62.85),(13.4,66.2),
          (16.14,68.94),(16.14,70.04)]
    near=[(32.875,77.375),(33.425,77.375),(37.50,73.30),(37.50,67.68),
          (40.1,65.08),(40.1,56.65)]
    far=[(74.4,70.25),(82.675,70.25),(88.125,75.70)]
    groups={}
    for key,net,layer,nodes in [('feed','B_EARLY','In3.Cu',feed),
           ('near','HREF','In5.Cu',near),('far','HREF','In5.Cu',far)]:
        groups[key]=[track(net,layer,a,b)for a,b in zip(nodes,nodes[1:])]
    assert [q['width']for q in groups['feed']]==[.5,.5,.4,.5,.5,.5]
    return groups


def trial(stage,write=False):
    path=board_path(stage)
    data=board(path)
    hashes,_=check_identity(path,data,stage)
    b,c,f,t=data
    plan=reserve.summarize(data,PLAN,load(INPUTS[0]))
    r=reserve.pair_inventory(c,f,PLAN,.15,.15)
    record=dict(stage=stage,hashes=hashes,release=False,hardware_verified=False,
        operation_authorized=False,H4=plan['mounts']['H4'],
        nominal=plan['air_surface']['air'],pairs=r['pairs'],
        adverse_mm=.15,below_air=r['below_air'],below_surface=r['below_surface'],
        slot_low=r['worst_at_cut']['bound'],ground=readback.planes(f,t,PLAN)['In1.Cu'])
    q=save(record,stage.lower()+'.json',write)
    print('reader.py',stage,hashes['.kicad_pcb'][:12],q['pairs'],'fixed pairs',
         len(q['below_air']),'below target at 0.15 mm. H4',q['H4']['metal']['gap'])


if __name__=='__main__':
    assert __debug__ and sys.argv[1] in ('Bend','Center')
    trial(sys.argv[1],sys.argv[2:]==['--write'])
