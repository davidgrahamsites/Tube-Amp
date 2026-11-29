"""Verify the two keyed power-entry headers of the 5+2 candidate and solve their copper branch resistances.

JC021 is the five-position Phoenix header for both winding ends, both bridge outputs and the positive feed.
JC022 is the two-position JST VH header for ground and the negative feed.
This check replaces check_bank_interface.py on a board that carries JC021 and JC022. The tab check stays
in use for the CB-144 four-diode board and for older snapshots.

Two orientations of JC021 use the same five holes and the same tracks:
  A  as routed in the CB-145 trial. Pin 1 is CTRL_RAW. Correct when the plug overhangs past the long header wall.
  B  header turned 180 degrees. Pin 1 is BRIDGE_NEG. Correct when the plug overhangs past the short header wall.
The header wall that is farther from the pin row is the long wall. Read the real parts before choosing.

Every coordinate is read from the saved board. Part dimensions are listed in PLUGS with their sources.
Arithmetic on layout geometry, not a measurement.
"""
from collections import defaultdict
from heapq import heappop, heappush
from pathlib import Path
import hashlib
import json
import math
import os
import sys
import pcbnew as k
from check_bank_interface import HV, PLATING_UM, RHO_20C, box, foil_mm, gap, pad_box, resistance

MODULE=Path(__file__).resolve().parents[1]
SOURCE=MODULE/'boards/Renegade_PowerControl.kicad_pcb'
CURRENT=MODULE/'review/keyed-entry-interface.json'
STOCK=Path(os.environ.get('KICAD10_FOOTPRINT_DIR','/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints'))
VARIANTS={
    'A':'keyed-5+2-A: JC021 as routed in the CB-145 trial, pin 1 = CTRL_RAW; for a plug that overhangs past the long header wall',
    'B':'keyed-5+2-B: JC021 turned 180 degrees on the same holes, pin 1 = BRIDGE_NEG; for a plug that overhangs past the short header wall',
}
# Net at each JC021 hole, from the hole nearest R801 to the hole nearest the board edge. Fixed by the trial copper.
JC021_HOLES=[('RAW_POS_IN','CTRL_RAW','RAW+','bank positive terminal to the U4 feed'),
             ('SEC_AC2','CTRL_AC2','AC2','transformer secondary end 2'),
             ('CHARGE_POS','BRIDGE_POS','BR+','bridge positive output to the bank positive terminal'),
             ('SEC_AC1','CTRL_AC1','AC1','transformer secondary end 1'),
             ('CHARGE_NEG','BRIDGE_NEG','BR-','bridge negative output to the bank negative terminal')]
JC022_HOLES=[('RETURN_GND','GND','GND','bank midpoint to board ground'),
             ('RAW_NEG_IN','NEG_RAW','RAW-','bank negative terminal to U7')]
PARTS={
    'JC021':dict(footprint='Connector_Phoenix_MSTB:PhoenixContact_MSTBVA_2,5_5-G-5,08_1x05_P5.08mm_Vertical',
                 value='MSTBVA 2,5/5-G-5,08',mpn='1755765',maker='Phoenix Contact',pitch_mm=5.08,drill_mm=1.4,
                 sheet='aux_rectifier',harness='W-JC021'),
    'JC022':dict(footprint='Connector_JST:JST_VH_B2P-VH-B_1x02_P3.96mm_Vertical',
                 value='B2P-VH-B(LF)(SN)',mpn='B2P-VH-B(LF)(SN)',maker='JST',pitch_mm=3.96,drill_mm=1.7,
                 sheet='negative_audio_rail',harness='W-JC022'),
}
# Plan size of the mated plug. depth_mm is across the pin row.
PLUGS={
    'JC021':dict(plug='MSTB 2,5/5-ST-5,08',plug_order_number='1757048',depth_mm=15.0,length_mm=25.4,
                 contacts='screw clamp, 0.2 to 2.5 mm2 (AWG 24 to 12), strip 7 mm, 0.5 to 0.6 Nm',
                 rating='12 A and 320 V (III/2) nominal for the family; pulse duty not published',
                 numbering='The plain plug carries no printed numbers. Position n of the plug mates header pin n. Pad 1 is the rounded-rectangle land.',
                 source='Phoenix 1755765 p.5 and 1757048 p.9. The seated plug extends 6.4 mm past the long header wall, on the negative X side of this board.',
                 header_drawing='https://media.digikey.com/pdf/Data%20Sheets/Phoenix%20Contact%20PDFs/1755765.pdf',
                 plug_drawing='https://www.farnell.com/datasheets/3625644.pdf',
                 mated_height_mm=22.0, overhang_past_long_wall_mm=6.4, overhang_direction_known=True),
    'JC022':dict(plug='VHR-2N',plug_order_number='VHR-2N',depth_mm=10.5,length_mm=7.86,
                 contacts='SVH-41T-P1.1 crimp, AWG 20 to 16',
                 rating='10 A with AWG 16 and 250 V for the family; pulse duty not published',
                 numbering='Circuit 1 of the housing mates header pin 1. Pad 1 is the rectangular land. Confirm the mark on the actual housing.',
                 source='JST eVH.pdf: header 7.86 x 8.5 mm, mated depth 10.5 mm.',
                 overhang_direction_known=False),
}
# CB-145 trial record, review/bank-connector-trial.json. Kept for comparison.
TRIAL_BOX={'JC021':[164.8,6.64,179.8,34.04],'JC022':[140.55,70.2,148.41,82.7]}
RESERVES=[(195,8,238,33,'reserve MAIN / BYPASS driver cells'),(187,77,206,89,'reserve U4 T7'),(124,77,140,89,'reserve U6 T7')]
ABSENT=('JC008','JC009','JC014','JC015','JC016','JC017','JC018','C201','C208')
BRANCH_LOADS={'CTRL_AC1':['D201.3','D203.2'],'CTRL_AC2':['D202.3','D204.2'],'BRIDGE_POS':['D201.2','D202.2'],
              'BRIDGE_NEG':['D203.1','D203.3','D204.1','D204.3'],'CTRL_RAW':['R801.1'],
              'NEG_RAW':['C212.2','U7.2'],'GND':['C212.1','U7.1']}
OTHER_MEMBERS={'CTRL_AC1':{('D201','1'),('D201','3'),('D203','2')},'CTRL_AC2':{('D202','1'),('D202','3'),('D204','2')},
               'BRIDGE_POS':{('D201','2'),('D202','2')},'BRIDGE_NEG':{('D203','1'),('D203','3'),('D204','1'),('D204','3')},
               'CTRL_RAW':{('R801','1'),('C209','1'),('D205','1'),('D207','1')},
               'NEG_RAW':{('C212','2'),('U7','2'),('D208','2')}}
LEGEND_MARGIN_MM=0.25
TIE_OHM=1e-6


def present(board):
    """True when the board carries both keyed headers."""
    return all(board.FindFootprintByReference(ref) for ref in PARTS)


def variant(board):
    """A or B, from the direction of the JC021 pin row."""
    f=board.FindFootprintByReference('JC021')
    step=f.FindPadByNumber('2').GetPosition()-f.FindPadByNumber('1').GetPosition()
    assert step.x==0 and abs(step.y)==5080000,step
    return 'A' if step.y<0 else 'B'


def pin_map(board):
    """{ref: {pin number: (pin name, net, legend, use)}} for the orientation on this board."""
    holes=JC021_HOLES if variant(board)=='A' else JC021_HOLES[::-1]
    return {'JC021':{str(i+1):row for i,row in enumerate(holes)},
            'JC022':{str(i+1):row for i,row in enumerate(JC022_HOLES)}}


def mm(v):
    return round(v/1e6,4)


def fab_box(f):
    """Header body outline from the footprint fabrication layer, in board millimetres."""
    shapes=[i for i in f.GraphicalItems() if i.GetLayer()==k.F_Fab and isinstance(i,k.PCB_SHAPE)]
    assert shapes,f.GetReference()
    boxes=[i.GetBoundingBox() for i in shapes]
    half=max(i.GetWidth() for i in shapes)/2
    return [mm(min(b.GetLeft() for b in boxes)+half),mm(min(b.GetTop() for b in boxes)+half),
            mm(max(b.GetRight() for b in boxes)-half),mm(max(b.GetBottom() for b in boxes)-half)]


def overhang_cases(ref,body,pads):
    """Mated outline for an overhang past the long wall and past the short wall. The plug is centred on the pin row."""
    plug=PLUGS[ref]
    axis=0 if pads[0][0]==pads[1][0] else 1      # direction across the pin row
    along=1-axis
    row=pads[0][axis]
    centre=sum(p[along] for p in pads)/len(pads)
    low,high=body[axis],body[axis+2]
    assert plug['depth_mm']>=high-low-1e-6,(ref,'plug is shallower than the header body')
    span=[min(body[along],centre-plug['length_mm']/2),max(body[along+2],centre+plug['length_mm']/2)]
    past_low=[high-plug['depth_mm'],high]
    past_high=[low,low+plug['depth_mm']]
    long_is_low=(row-low)>(high-row)
    def area(across):
        b=[0,0,0,0]
        b[axis],b[axis+2]=across
        b[along],b[along+2]=span
        return [round(v,3) for v in b]
    cases={'past_long_wall':area(past_low if long_is_low else past_high),
           'past_short_wall':area(past_high if long_is_low else past_low)}
    cases['both']=[round(min(c[i] for c in cases.values()) if i<2 else max(c[i] for c in cases.values()),3) for i in range(4)]
    walls=dict(long_wall_from_pin_row_mm=round(max(row-low,high-row),3),short_wall_from_pin_row_mm=round(min(row-low,high-row),3),
               long_wall_faces=('-' if long_is_low else '+')+'xy'[axis])
    return cases,walls


def text_box(text):
    b=text.GetBoundingBox()
    return [mm(b.GetLeft()),mm(b.GetTop()),mm(b.GetRight()),mm(b.GetBottom())]


def overlaps(a,b):
    return a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]


def spacing(a,b):
    return -1.0 if overlaps(a,b) else gap(a,b)


def part_boxes(f):
    yard=f.GetCourtyard(k.F_CrtYd)
    return [box(f)] if yard.OutlineCount() else [pad_box(p) for p in f.Pads()]


def neighbours(board,ref,area):
    """Gaps from one mated outline to every other courtyard or pad box, the reserves and the board edge."""
    best={}
    for f in board.GetFootprints():
        if f.GetReference()==ref: continue
        for b in part_boxes(f):
            value=round(spacing(area,b),2)
            best[f.GetReference()]=min(value,best.get(f.GetReference(),99))
    for x0,y0,x1,y1,name in RESERVES:
        best[name]=round(spacing(area,[x0,y0,x1,y1]),2)
    edge=board.GetBoardEdgesBoundingBox()
    edge_gap=min(area[0]-mm(edge.GetLeft()),area[1]-mm(edge.GetTop()),mm(edge.GetRight())-area[2],mm(edge.GetBottom())-area[3])
    ordered=sorted((v,n) for n,v in best.items())
    return dict(edge_gap_mm=round(edge_gap,2),nearest_gaps_mm=[[v,n] for v,n in ordered[:6]],
                overlaps_in_plan=[n for v,n in ordered if v<0])


def front_legends(board):
    """Every visible front legend text as (name, box, owner reference or None)."""
    rows=[]
    for f in board.GetFootprints():
        for field in f.GetFields():
            if field.IsVisible() and field.GetLayer()==k.F_SilkS:
                rows.append((f'{f.GetReference()} {field.GetName().lower()}',text_box(field),f.GetReference()))
    for item in board.GetDrawings():
        if item.GetLayer()==k.F_SilkS and isinstance(item,k.PCB_TEXT):
            rows.append(('board text '+item.GetText(),text_box(item),None))
    return rows


def legend_check(board,name,area,keep_clear,legends,owner):
    """One legend against the plug outlines it must clear, every other part, every other legend and the board edge.

    The owner header is covered by its own plug outline, which contains the header body."""
    worst=[99,'']
    def note(value,what):
        if value<worst[0]: worst[:]=[round(value,3),what]
    for what,outline in keep_clear.items():
        note(spacing(area,outline),what)
    for f in board.GetFootprints():
        if f.GetReference()!=owner:
            for b in part_boxes(f):
                note(spacing(area,b),f.GetReference())
    for p in board.GetPads():
        if p.GetParentFootprint().GetReference()!=owner:
            note(spacing(area,pad_box(p)),f'{p.GetParentFootprint().GetReference()} pad {p.GetNumber() or "hole"}')
    for other,b,_ in legends:
        if other!=name:
            note(spacing(area,b),other+' legend')
    edge=board.GetBoardEdgesBoundingBox()
    note(min(area[0]-mm(edge.GetLeft()),area[1]-mm(edge.GetTop()),mm(edge.GetRight())-area[2],mm(edge.GetBottom())-area[3])-1.0,'1 mm board edge band')
    return dict(box_mm=area,smallest_gap_mm=worst[0],smallest_gap_to=worst[1],clear=worst[0]>=LEGEND_MARGIN_MM)


def joined_copper(board,nets,foil,plating_um):
    """Centre-line graph of the named nets that also joins copper which meets away from a shared end point.

    The trial routes land on existing tracks and lands part-way along them. A track end, via or pad centre that lies
    within the half width of another segment of its net and layer is joined to that segment at the nearest
    centre-line point. A track end or via inside a pad land is joined to the pad centre. Pad metal is a tie.
    Returns edges (node, node, length mm, ohm) with pad terminals named ('pin', ref, number).
    """
    thickness=board.GetDesignSettings().GetBoardThickness()/1e6
    edges=[]
    points=defaultdict(list)   # (net, layer) -> [(x, y, width nm)]
    segments=[]
    def rho(length,width):
        return max(TIE_OHM,RHO_20C*length/(width*foil))
    for t in board.GetTracks():
        net=t.GetNetname()
        if net not in nets: continue
        assert not isinstance(t,k.PCB_ARC),'arcs are not measured by this check'
        if isinstance(t,k.PCB_VIA):
            p=t.GetPosition()
            drill=t.GetDrillValue()/1e6
            wall=plating_um/1000
            edges.append(((net,p.x,p.y,k.F_Cu),(net,p.x,p.y,k.B_Cu),thickness,RHO_20C*thickness/(math.pi*(drill*wall-wall*wall))))
            for layer in (k.F_Cu,k.B_Cu):
                points[net,layer].append((p.x,p.y,t.GetWidth(layer)))
        else:
            a,b=t.GetStart(),t.GetEnd()
            segments.append((net,t.GetLayer(),a.x,a.y,b.x,b.y,t.GetWidth()))
            for p in (a,b):
                points[net,t.GetLayer()].append((p.x,p.y,t.GetWidth()))
    for f in board.GetFootprints():
        for p in f.Pads():
            net=p.GetNetname()
            if net not in nets: continue
            terminal=('pin',f.GetReference(),p.GetNumber())
            c=p.GetPosition()
            for layer in (k.F_Cu,k.B_Cu):
                if not p.IsOnLayer(layer): continue
                edges.append((terminal,(net,c.x,c.y,layer),0,TIE_OHM))
                for x,y,_ in set(points[net,layer]):
                    if (x,y)!=(c.x,c.y) and p.HitTest(k.VECTOR2I(x,y)):
                        edges.append(((net,c.x,c.y,layer),(net,x,y,layer),math.hypot(x-c.x,y-c.y)/1e6,TIE_OHM))
                points[net,layer].append((c.x,c.y,min(p.GetSize().x,p.GetSize().y)))
    for net,layer,ax,ay,bx,by,width in segments:
        dx,dy=bx-ax,by-ay
        length=math.hypot(dx,dy)
        stops={0.0:(ax,ay),1.0:(bx,by)}
        if length:
            for x,y,other in set(points[net,layer]):
                if (x,y) in ((ax,ay),(bx,by)): continue
                t=max(0.0,min(1.0,((x-ax)*dx+(y-ay)*dy)/(length*length)))
                qx,qy=round(ax+t*dx),round(ay+t*dy)
                away=math.hypot(x-qx,y-qy)
                if away<=width/2:
                    stops.setdefault(t,(qx,qy))
                    qx,qy=stops[t]
                    if (qx,qy)!=(x,y):
                        edges.append(((net,x,y,layer),(net,qx,qy,layer),away/1e6,rho(away/1e6,min(width,other)/1e6)))
        ordered=sorted(stops.items())
        for (t0,p0),(t1,p1) in zip(ordered,ordered[1:]):
            piece=(t1-t0)*length/1e6
            edges.append(((net,*p0,layer),(net,*p1,layer),piece,rho(piece,width/1e6)))
    return edges


def route_length(edges,a,b):
    """Shortest centre-line length in millimetres between two terminals, or None when they are not joined."""
    near=defaultdict(list)
    for m,n,length,_ in edges:
        near[m].append((n,length)); near[n].append((m,length))
    queue=[(0.0,0,a)]
    seen=set()
    count=0
    while queue:
        length,_,node=heappop(queue)
        if node==b: return round(length,3)
        if node in seen: continue
        seen.add(node)
        for target,cost in near[node]:
            if target not in seen:
                count+=1
                heappush(queue,(length+cost,count,target))
    return None


def verify(board=None,source=SOURCE):
    source=Path(source)
    board=board or k.LoadBoard(str(source))
    fps={f.GetReference():f for f in board.GetFootprints()}
    assert not set(ABSENT)&set(fps),sorted(set(ABSENT)&set(fps))
    which=variant(board)
    pins=pin_map(board)
    headers={}
    cases={}
    contact={}
    for ref,want in PARTS.items():
        f=fps[ref]
        library,name=want['footprint'].split(':')
        sample=k.FootprintLoad(str(STOCK/(library+'.pretty')),name)
        def lands(fp):
            return sorted((p.GetNumber(),p.GetFPRelativePosition().x,p.GetFPRelativePosition().y,p.GetSize().x,p.GetSize().y,
                           p.GetDrillSize().x,p.GetShape()) for p in fp.Pads())
        assert (f.GetFPIDAsString(),f.GetValue(),f.GetFieldText('Selected_MPN'))==(want['footprint'],want['value'],want['mpn']),ref
        assert f.GetLayer()==k.F_Cu and lands(f)==lands(sample),(ref,'differs from the stock KiCad footprint')
        assert f.GetPath().AsString().count('/')==1 and len(f.GetPath().AsString())==37,(ref,'no schematic link')
        pads=sorted(f.Pads(),key=lambda p:int(p.GetNumber()))
        assert [p.GetNumber() for p in pads]==list(pins[ref]),ref
        assert all(p.GetDrillSize().x==round(want['drill_mm']*1e6) for p in pads),ref
        rows=[]
        for p in pads:
            function,net,legend,use=pins[ref][p.GetNumber()]
            assert (p.GetNetname(),p.GetPinFunction())==(net,function),(ref,p.GetNumber(),p.GetNetname(),p.GetPinFunction())
            high=min((gap(pad_box(p),pad_box(q)),q.GetParentFootprint().GetReference()) for q in board.GetPads() if q.GetNetname() in HV)
            assert high[0]>=5.5,(ref,p.GetNumber(),high)
            contact[net]=f'{ref}.{p.GetNumber()}'
            rows.append(dict(pin=p.GetNumber(),name=function,net=net,wire=f'{want["harness"]}-{p.GetNumber()}',use=use,legend=legend,
                             centre_mm=[mm(p.GetPosition().x),mm(p.GetPosition().y)],
                             nearest_high_voltage_pad=[high[1],round(high[0],3)]))
        # Pin n and pin n+1 are one pitch apart on a straight row, so the pad order is the plug order.
        steps=[(b.GetPosition()-a.GetPosition()) for a,b in zip(pads,pads[1:])]
        assert len({(s.x,s.y) for s in steps})==1 and steps[0].EuclideanNorm()==round(want['pitch_mm']*1e6),(ref,steps)
        body=fab_box(f)
        cases[ref],walls=overhang_cases(ref,body,[r['centre_mm'] for r in rows])
        headers[ref]=dict(value=want['value'],footprint=want['footprint'],maker=want['maker'],order_number=want['mpn'],
                          sheet=want['sheet']+'.kicad_sch',symbol_link=f.GetPath().AsString(),
                          centre_mm=[mm(f.GetPosition().x),mm(f.GetPosition().y)],rotation_deg=f.GetOrientationDegrees(),
                          pitch_mm=want['pitch_mm'],finished_drill_mm=want['drill_mm'],pins=rows,
                          adjacent_pins=[dict(pins=[a['pin'],b['pin']],nets=[a['net'],b['net']]) for a,b in zip(rows,rows[1:])],
                          row_step_mm=[mm(steps[0].x),mm(steps[0].y)],header_body_mm=body,**walls,
                          plug=dict(PLUGS[ref],harness=want['harness']))
    # JC021 is built for one overhang direction. JC022 has room for either.
    design={'JC021':['past_long_wall'] if which=='A' else ['past_short_wall'],'JC022':['past_long_wall','past_short_wall']}
    legends=front_legends(board)
    for ref in PARTS:
        outlines={}
        for name,area in cases[ref].items():
            outlines[name]=dict(mated_box_mm=area,**neighbours(board,ref,area),
                                legends_covered=sorted(n for n,b,_ in legends if overlaps(area,b)))
        trial=TRIAL_BOX[ref]
        outlines['trial_record']=dict(mated_box_mm=trial,
                                      contains={n:all(trial[i]<=cases[ref][n][i]+1e-6 for i in (0,1)) and all(trial[i]>=cases[ref][n][i]-1e-6 for i in (2,3))
                                                for n in ('past_long_wall','past_short_wall')})
        headers[ref]['mated_outline']=outlines
        headers[ref]['design_overhang']=design[ref]
        for name in design[ref]:
            assert not outlines[name]['overlaps_in_plan'],(ref,name,outlines[name]['overlaps_in_plan'])
        other=[n for n in ('past_long_wall','past_short_wall') if n not in design[ref]]
        headers[ref]['if_the_plug_overhangs_the_other_way']={n:outlines[n]['overlaps_in_plan'] for n in other}
        keep={f'{r} mated outline, {n}':cases[r][n] for r in PARTS for n in design[r]}
        checks={}
        own=[(n,b) for n,b,_ in legends if n==f'{ref} reference']
        assert len(own)==1,(ref,'reference legend is hidden or missing')
        checks['reference']=legend_check(board,own[0][0],own[0][1],keep,legends,ref)
        for row in headers[ref]['pins']:
            found=[(n,b) for n,b,_ in legends if n=='board text '+row['legend']]
            assert len(found)==1,(ref,row['legend'])
            n,b=found[0]
            centre=((b[0]+b[2])/2,(b[1]+b[3])/2)
            nearest=min((math.hypot(centre[0]-q.GetPosition().x/1e6,centre[1]-q.GetPosition().y/1e6),q.GetNetname(),q.GetParentFootprint().GetReference(),q.GetNumber())
                        for q in board.GetPads() if q.GetParentFootprint().GetReference() in PARTS)
            check=legend_check(board,n,b,keep,legends,ref)
            check['nearest_header_pad']=f'{nearest[2]}.{nearest[3]} {nearest[1]}'
            # The printed net name sits beside the hole that carries that net.
            assert (nearest[2],nearest[3],nearest[1])==(ref,row['pin'],row['net']),(ref,row['legend'],nearest)
            checks['pin '+row['pin']+' '+row['legend']]=check
        headers[ref]['legends']=checks
    unclear={f'{ref} {n}':c for ref in PARTS for n,c in headers[ref]['legends'].items() if not c['clear']}
    assert not unclear,unclear
    members=defaultdict(set)
    wanted={net:set(pads) for net,pads in OTHER_MEMBERS.items()}
    for net in wanted:
        wanted[net].add(tuple(contact[net].split('.')))
    for p in board.GetPads():
        if p.GetNetname() in wanted and (p.IsOnLayer(k.F_Cu) or p.IsOnLayer(k.B_Cu)):
            members[p.GetNetname()].add((p.GetParentFootprint().GetReference(),p.GetNumber()))
    assert dict(members)==wanted,dict(members)
    foil=foil_mm(source)
    tracks=list(board.GetTracks())
    branches={}
    for net,loads in BRANCH_LOADS.items():
        rows={}
        solved={plating:joined_copper(board,{net},foil,plating) for plating in PLATING_UM}
        for load in loads:
            a,b=contact[net],load
            ends=[('pin',*name.split('.')) for name in (a,b)]
            length=route_length(solved[25],*ends)
            assert length is not None,('open copper',a,b)
            ohms={plating:resistance([(m,n,r) for m,n,_,r in edges],*ends) for plating,edges in solved.items()}
            rows[a+' to '+b]=dict(shortest_copper_mm=length,
                                  milliohm_20C=round(1000*ohms[25],3),milliohm_100C=round(1000*ohms[25]*(1+.00393*80),3),
                                  milliohm_20C_by_via_plating_um={str(p):round(1000*r,3) for p,r in ohms.items()})
        branches[net]=rows
    vias=defaultdict(int)
    widths=defaultdict(set)
    for t in tracks:
        if isinstance(t,k.PCB_VIA): vias[t.GetNetname()]+=1
        elif t.GetNetname() in BRANCH_LOADS: widths[t.GetNetname()].add((board.GetLayerName(t.GetLayer()),t.GetWidth()/1e6))
    return dict(checkpoint='CB-147',variant=VARIANTS[which],board=str(source),project=str(source.with_suffix('.kicad_pro')),
                rules=str(source.with_suffix('.kicad_dru')),pcb_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                headers=headers,absent_footprints=list(ABSENT),net_members={n:sorted(map(list,m)) for n,m in wanted.items()},
                copper=dict(foil_um=round(1000*foil),resistivity_ohm_mm_20C=RHO_20C,
                            method='Nodal solve over native track centre lines. Pad metal is a tie. Copper that meets inside a track width or a land is joined at the nearest centre-line point. Width outside the centre lines is not credited. The mesh solution in ../aux-supply/results/repacked-bank-copper.json is the stronger estimate for the same tracks.',
                            track_layers_and_widths_mm={n:sorted(map(list,w)) for n,w in widths.items()}),
                vias_by_net=dict(sorted(vias.items())),branches=branches,
                legend_margin_mm=LEGEND_MARGIN_MM,mating_envelope_verified=False,seating_and_extraction_proven=False,
                hardware_verified=False,fabrication_release=False)


if __name__=='__main__':
    source=Path(sys.argv[1]) if len(sys.argv)>1 else SOURCE
    target=Path(sys.argv[2]) if len(sys.argv)>2 else CURRENT
    result=verify(source=source)
    target.write_text(json.dumps(result,indent=2)+'\n')
    print(result['variant'])
    for ref,h in result['headers'].items():
        print(ref,[(p['pin'],p['net']) for p in h['pins']])
        for name,o in h['mated_outline'].items():
            print('  ',name,o['mated_box_mm'],o.get('nearest_gaps_mm',[])[:3],o.get('overlaps_in_plan'),o.get('legends_covered'),o.get('contains',''))
        for name,c in h['legends'].items():
            print('   legend',name,c['smallest_gap_mm'],c['smallest_gap_to'])
