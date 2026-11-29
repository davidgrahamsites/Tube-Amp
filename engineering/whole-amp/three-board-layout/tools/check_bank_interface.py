"""Verify the removable reservoir-bank tabs and solve their copper branch resistances."""
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import math
import sys
import re
import numpy as np
import pcbnew as k
from copper_paths import shortest, track_graph
import rectifier_copper

MODULE=Path(__file__).resolve().parents[1]
SOURCE=MODULE/'boards/Renegade_PowerControl.kicad_pcb'
PACKAGE='Renegade_Trial:TE_63849-1_FASTON250_PCB_Tab'
TABS={'JC014':'BRIDGE_POS','JC015':'BRIDGE_NEG','JC016':'CTRL_RAW','JC017':'NEG_RAW','JC018':'GND'}
MEMBERS={'BRIDGE_POS':{('D201','2'),('D202','2'),('JC014','1')},
         'BRIDGE_NEG':{('D203','3'),('D204','3'),('JC015','1')},
         'CTRL_RAW':{('JC016','1'),('R801','1'),('C209','1'),('D205','1'),('D207','1')},
         'NEG_RAW':{('JC017','1'),('C212','2'),('U7','2'),('D208','2')}}
BRANCHES={'BRIDGE_POS':[('D201.2','JC014.1'),('D202.2','JC014.1')],
          'BRIDGE_NEG':[('D203.3','JC015.1'),('D204.3','JC015.1')],
          'CTRL_RAW':[('JC016.1','R801.1')],
          'NEG_RAW':[('JC017.1','C212.2'),('JC017.1','U7.2')],
          'GND':[('JC018.1','C212.1'),('JC018.1','U7.1')]}
HV={'B_EARLY','B_PRE','B_RAW','B_RECT','B_SCREEN','HV_A','HV_B','HV_CAP_MID','HV_MID_A','HV_MID_B'}
RHO_20C=1.724e-5  # ohm mm, annealed copper
TIE=1e-6          # ohm, joins the two legs of one tab and both faces of a filled hole
PLATING_UM=(18,25,35)
HISTORY='bank-interface.json'
CURRENT=MODULE/'review/trench-bank-interface.json'


def expectations(board):
    """Net members, branch list, via count and checkpoint for the rectifier package on this board.

    The CB-144 trial package adds a second anode lead, pad 1, to both negative-side rectifiers and one via at D204.
    """
    second=[n for n in rectifier_copper.package(board)[1]['anodes'] if n!='3']
    members={net:set(pins) for net,pins in MEMBERS.items()}
    branches={net:list(pairs) for net,pairs in BRANCHES.items()}
    for number in second:
        for ref in ('D203','D204'):
            members['BRIDGE_NEG'].add((ref,number))
            branches['BRIDGE_NEG'].append((f'{ref}.{number}','JC015.1'))
    return members,branches,(4,'CB-144') if second else (3,'CB-139')


def foil_mm(path):
    foil=re.findall(r'\(layer "([FB]\.Cu)"\s*\(type "copper"\)\s*\(thickness ([\d.]+)\)',path.read_text())
    assert len(foil)==2 and len({t for _,t in foil})==1,foil
    return float(foil[0][1])


def network(board,nets,foil,plating_um):
    """Resistor list for the named nets. Nodes are track ends, pad faces and one terminal per pad name."""
    edges=[]
    thickness=board.GetDesignSettings().GetBoardThickness()/1e6
    for f in board.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() not in nets: continue
            terminal=('pin',f.GetReference(),p.GetNumber())
            for layer in (k.F_Cu,k.B_Cu):
                if p.IsOnLayer(layer):
                    edges.append((terminal,(p.GetNetname(),p.GetPosition().x,p.GetPosition().y,layer),TIE))
    vias=0
    for t in board.GetTracks():
        net=t.GetNetname()
        if net not in nets: continue
        if isinstance(t,k.PCB_VIA):
            drill=t.GetDrillValue()/1e6
            wall=plating_um/1000
            barrel=RHO_20C*thickness/(math.pi*(drill*wall-wall*wall))
            pos=t.GetPosition()
            edges.append(((net,pos.x,pos.y,k.F_Cu),(net,pos.x,pos.y,k.B_Cu),barrel))
            vias+=1
        elif t.GetLength()>0:
            a,b=t.GetStart(),t.GetEnd()
            edges.append(((net,a.x,a.y,t.GetLayer()),(net,b.x,b.y,t.GetLayer()),
                          RHO_20C*(t.GetLength()/1e6)/((t.GetWidth()/1e6)*foil)))
    return edges,vias


def resistance(edges,a,b):
    """Two-terminal resistance in ohms by nodal analysis of the connected copper."""
    near=defaultdict(list)
    for m,n,r in edges:
        near[m].append((n,r)); near[n].append((m,r))
    assert a in near and b in near,(a,b)
    seen=[a]; index={a:0}
    for m in seen:
        for n,_ in near[m]:
            if n not in index:
                index[n]=len(seen); seen.append(n)
    assert b in index,('open copper',a,b)
    g=np.zeros((len(seen),len(seen)))
    for m in seen:
        for n,r in near[m]:
            g[index[m],index[m]]+=1/r
            g[index[m],index[n]]-=1/r
    keep=[i for i in range(len(seen)) if i!=index[b]]
    current=np.zeros(len(seen)); current[index[a]]=1
    volts=np.linalg.solve(g[np.ix_(keep,keep)],current[keep])
    return float(volts[keep.index(index[a])])


def box(f):
    yard=f.GetCourtyard(k.F_CrtYd)
    area=yard.BBox() if yard.OutlineCount() else f.GetBoundingBox(False,False)
    return [v/1e6 for v in (area.GetLeft(),area.GetTop(),area.GetRight(),area.GetBottom())]


def gap(a,b):
    dx=max(0,a[0]-b[2],b[0]-a[2]); dy=max(0,a[1]-b[3],b[1]-a[3])
    return math.hypot(dx,dy)


def pad_box(p):
    b=p.GetBoundingBox()
    return [v/1e6 for v in (b.GetLeft(),b.GetTop(),b.GetRight(),b.GetBottom())]


def verify(board=None,source=SOURCE):
    board=board or k.LoadBoard(str(source))
    fps={f.GetReference():f for f in board.GetFootprints()}
    assert not {'C201','C208'}&set(fps),'obsolete 1000u placeholders are still placed'
    sample=k.FootprintLoad(str(MODULE/'packages/Renegade_Trial.pretty'),PACKAGE.split(':')[1])
    want=sorted((p.GetNumber(),p.GetFPRelativePosition().x,p.GetFPRelativePosition().y,p.GetSize().x,p.GetSize().y,p.GetDrillSize().x)
                for p in sample.Pads())
    assert want==[('1',-2540000,0,2600000,3600000,1400000),('1',2540000,0,2600000,3600000,1400000)],want
    tabs={}
    for ref,net in TABS.items():
        f=fps[ref]
        assert (f.GetFPIDAsString(),f.GetValue(),f.GetFieldText('Selected_MPN'))==(PACKAGE,net,'63849-1'),ref
        pads=list(f.Pads())
        assert [(p.GetNumber(),p.GetNetname()) for p in pads]==[('1',net)]*2,ref
        got=sorted((p.GetNumber(),p.GetFPRelativePosition().x,p.GetFPRelativePosition().y,p.GetSize().x,p.GetSize().y,p.GetDrillSize().x)
                   for p in pads)
        assert got==want,ref
        yard=box(f)
        others={r:gap(yard,box(o)) for r,o in fps.items() if r!=ref}
        nearest=min(others,key=others.get)
        assert others[nearest]>0,(ref,nearest)
        high=min((gap(pad_box(p),pad_box(q)),q.GetParentFootprint().GetReference()) for p in pads
                 for q in board.GetPads() if q.GetNetname() in HV)
        assert high[0]>=5.5,(ref,high)
        tabs[ref]=dict(net=net,center_mm=[f.GetPosition().x/1e6,f.GetPosition().y/1e6],rotation_deg=f.GetOrientationDegrees(),
                       leg_centers_mm=sorted([p.GetPosition().x/1e6,p.GetPosition().y/1e6] for p in pads),
                       mating_envelope_mm=[round(v,3) for v in yard],nearest_courtyard=[nearest,round(others[nearest],3)],
                       nearest_high_voltage_pad=[high[1],round(high[0],3)])
    wanted,wanted_branches,(via_count,checkpoint)=expectations(board)
    members=defaultdict(set)
    for p in board.GetPads():
        if p.GetNetname() in wanted and (p.IsOnLayer(k.F_Cu) or p.IsOnLayer(k.B_Cu)):
            members[p.GetNetname()].add((p.GetParentFootprint().GetReference(),p.GetNumber()))
    assert dict(members)==wanted,dict(members)
    foil=foil_mm(source)
    tracks=list(board.GetTracks())
    pad_nodes,graph=track_graph(board,tracks)
    branches={}
    for net,pairs in wanted_branches.items():
        rows={}
        for a,b in pairs:
            ends=[('pin',*name.split('.')) for name in (a,b)]
            ohms={}
            for plating in PLATING_UM:
                edges,vias=network(board,{net},foil,plating)
                ohms[plating]=resistance(edges,*ends)
            row=dict(shortest_copper_mm=shortest(pad_nodes,graph,tuple(a.split('.')),tuple(b.split('.'))),
                     milliohm_20C=round(1000*ohms[25],3),milliohm_75C=round(1000*ohms[25]*(1+.00393*55),3))
            if net=='BRIDGE_NEG':
                row['milliohm_20C_by_via_plating_um']={str(p):round(1000*r,3) for p,r in ohms.items()}
            rows[a+' to '+b]=row
        branches[net]=rows
    via_list=[t for t in tracks if isinstance(t,k.PCB_VIA)]
    assert {v.GetNetname() for v in via_list}=={'BRIDGE_NEG'} and len(via_list)==via_count
    widths=defaultdict(set)
    for t in tracks:
        if not isinstance(t,k.PCB_VIA) and t.GetNetname() in BRANCHES:
            widths[t.GetNetname()].add((board.GetLayerName(t.GetLayer()),t.GetWidth()/1e6))
    solder_pads=sorted(r for r,f in fps.items() if f.GetFPIDAsString()=='Renegade_Whole:WirePad_1.3mm')
    critical={net:max((row['milliohm_20C'],name) for name,row in branches[net].items()) for net in ('BRIDGE_POS','BRIDGE_NEG')}
    return dict(checkpoint=checkpoint,pcb_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                connector=dict(mpn='63849-1',maker='TE Connectivity',family='FASTON 250 vertical PCB tab',footprint=PACKAGE,
                               legs=2,leg_pitch_mm=5.08,leg_pitch_tolerance_mm=.08,finished_drill_mm=1.4,finished_drill_tolerance_mm=.05,
                               board_thickness_range_mm=[1.57,2.36],body_width_mm=7.92,contact_mm=[6.35,.81],
                               geometry_source='TE drawing 63849 revision F3 and https://www.te.com/en/product-63849-1.html',
                               china_low_quantity_source_verified=True,
                               china_single_unit_listing='https://www.digikey.cn/zh/products/detail/te-connectivity-amp-connectors/63849-1/271178',
                               mating_part='TE 3-520116-2 insulated 16-14 AWG receptacle candidate; provisional 8.5 x 5.0 mm mated reserve',
                               mating_envelope_verified=False,seating_and_extraction_proven=False),
                removed_placeholders=['C201','C208'],tabs=tabs,net_members={n:sorted(map(list,m)) for n,m in wanted.items()},
                copper=dict(foil_um=round(1000*foil),resistivity_ohm_mm_20C=RHO_20C,
                            method='Nodal solve over native track centre lines. Pad and tab metal are ties. Track overlap outside shared end points is not credited.',
                            track_layers_and_widths_mm={n:sorted(map(list,w)) for n,w in widths.items()}),
                vias=dict(net='BRIDGE_NEG',count=via_count,drill_mm=.7,pad_mm=1.4,barrel_length_mm=1.6,plating_cases_um=list(PLATING_UM)),
                branches=branches,
                critical_charge_branch_milliohm_20C={net:dict(branch=name,milliohm=value) for net,(value,name) in critical.items()},
                soldered_wire_pads_remaining=solder_pads,ac_inputs_still_soldered=[r for r in ('JC008','JC009') if r in solder_pads],
                hardware_verified=False,fabrication_release=False)


if __name__=='__main__':
    # Pass an older board and a new output path to read a snapshot. The CB-139 receipt is history.
    source=Path(sys.argv[1]) if len(sys.argv)>1 else SOURCE
    import check_keyed_entry
    board=k.LoadBoard(str(source))
    if check_keyed_entry.present(board):
        target=Path(sys.argv[2]) if len(sys.argv)>2 else check_keyed_entry.CURRENT
        assert target.name not in {HISTORY,CURRENT.name}
        result=check_keyed_entry.verify(board,source)
        target.write_text(json.dumps(result,indent=2)+'\n')
        print(result['variant'])
        sys.exit(0)
    target=Path(sys.argv[2]) if len(sys.argv)>2 else CURRENT
    assert target.name!=HISTORY,'the CB-139 bank interface receipt is kept unchanged'
    result=verify(source=source)
    target.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(branches=result['branches'],critical=result['critical_charge_branch_milliohm_20C'],
                          tabs={r:(t['center_mm'],t['nearest_courtyard']) for r,t in result['tabs'].items()}),indent=1))
