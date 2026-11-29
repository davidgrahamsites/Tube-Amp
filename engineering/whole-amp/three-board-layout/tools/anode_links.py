"""Trace the board copper that joins anode leads A1 and A2 of each two-anode rectifier.

KiCad holds no jumper for this package, so pad 1 must reach pad 3 through routed tracks and vias.
Every path, gap and via position is read from the saved board. No coordinates are stored here.

verify() returns, for each rectifier:
  the ordered pad 1 to pad 3 path with every jog, layer change and width,
  its copper resistance from the bank-interface nodal solver,
  the smallest gap from both anode lands and from the link copper to any other net,
  the gap from each via to the nearest rectifier land,
  a cut trial: with the link copper lifted from pad 1, native DRC must report pad 1 open.
"""
from collections import defaultdict
from heapq import heappop, heappush
from pathlib import Path
import json
import os
import shutil
import subprocess
import tempfile
import pcbnew as k
import rectifier_copper
from check_bank_interface import foil_mm, network, resistance

CLI=os.environ.get('KICAD_CLI','/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')
LAYERS=(k.F_Cu,k.B_Cu)
SEARCH_NM=5_000_000
# Screening value for the solder-mask dam between a via and a surface land. Not a fabricator rule.
VIA_TO_LAND_MM=0.4
PLATING_UM=25
# Items taken off a board stay referenced here. When Python frees one, pcbnew loses the types of
# every board object in the process (seen with KiCad 10 Python 3.9).
REMOVED=[]


def mm(point):
    return [point.x/1e6,point.y/1e6]


def is_via(item):
    return isinstance(item,k.PCB_VIA)


def trace(board,net,start,goal):
    """Shortest routed path between two front-layer points. Returns [(item, layer entered), ...] in order."""
    thickness=board.GetDesignSettings().GetBoardThickness()
    near=defaultdict(list)
    for t in board.GetTracks():
        if t.GetNetname()!=net:
            continue
        if is_via(t):
            p=t.GetPosition()
            a,b,cost=(p.x,p.y,k.F_Cu),(p.x,p.y,k.B_Cu),thickness
        else:
            a,b=((p.x,p.y,t.GetLayer()) for p in (t.GetStart(),t.GetEnd()))
            cost=t.GetLength()
        near[a].append((b,cost,t))
        near[b].append((a,cost,t))
    first,last=((p.x,p.y,k.F_Cu) for p in (start,goal))
    queue=[(0,0,first,None)]
    came={}
    count=0
    while queue:
        length,_,node,step=heappop(queue)
        if node in came:
            continue
        came[node]=step
        if node==last:
            break
        for target,cost,item in near[node]:
            if target not in came:
                count+=1
                heappush(queue,(length+cost,count,target,(node,item)))
    assert last in came,('no routed copper between the anode pads',net,mm(start),mm(goal))
    path=[]
    node=last
    while came[node]:
        previous,item=came[node]
        path.append((item,node[2]))
        node=previous
    return path[::-1]


def gap_mm(a,b):
    """Edge-to-edge distance between two KiCad shapes, or None beyond the search range."""
    if a.Collide(b,0):
        return 0.0
    if not a.Collide(b,SEARCH_NM):
        return None
    low,high=0,SEARCH_NM
    while high-low>500:
        middle=(low+high)//2
        low,high=(low,middle) if a.Collide(b,middle) else (middle,high)
    return high/1e6


def describe(item):
    if isinstance(item,k.PAD):
        return f'{item.GetNetname() or "no net"} {item.GetParentFootprint().GetReference()} pad {item.GetNumber() or "hole"}'
    x,y=mm(item.GetPosition() if is_via(item) else item.GetStart())
    return f'{item.GetNetname()} {"via" if is_via(item) else "track"} at {x:.2f}, {y:.2f}'


def nearest_other_net(board,item,layers):
    """Smallest gap from one copper item to copper of any other net on the given layers."""
    best=None
    for layer in layers:
        shape=item.GetEffectiveShape(layer)
        for other in (*board.GetTracks(),*board.GetPads()):
            if other.GetNetname()==item.GetNetname() or not other.IsOnLayer(layer):
                continue
            gap=gap_mm(shape,other.GetEffectiveShape(layer))
            if gap is not None and (best is None or gap<best['gap_mm']):
                best=dict(gap_mm=round(gap,3),to=describe(other),layer=board.GetLayerName(layer))
    return best


def touches(item,pad):
    return item.IsOnLayer(k.F_Cu) and item.GetEffectiveShape(k.F_Cu).Collide(pad.GetEffectiveShape(k.F_Cu),0)


def links(board):
    """Pad 1 to pad 3 path for each rectifier, as {ref: (pad 1, pad 3, path)}."""
    found={}
    for ref in rectifier_copper.REFS:
        pads=rectifier_copper.copper_pads(board.FindFootprintByReference(ref))
        first,last=pads['1'],pads['3']
        assert first.GetNetname()==last.GetNetname()!='',ref
        found[ref]=(first,last,trace(board,first.GetNetname(),first.GetPosition(),last.GetPosition()))
    return found


def drc_open_pads(board_file):
    report=board_file.with_suffix('.json')
    subprocess.run([CLI,'pcb','drc','--format','json','--severity-all','--all-track-errors','-o',str(report),str(board_file)],
                   check=True,stdout=subprocess.DEVNULL)
    return [i['description'] for row in json.loads(report.read_text())['unconnected_items'] for i in row['items']]


def drc_open_pads_in_copy(source):
    """Open pads of the unmodified board, read the same way as the cut trial."""
    source=Path(source)
    with tempfile.TemporaryDirectory() as scratch:
        copy=Path(scratch)/source.name
        for suffix in ('.kicad_pcb','.kicad_pro','.kicad_dru'):
            shutil.copy(source.with_suffix(suffix),copy.with_suffix(suffix))
        return drc_open_pads(copy)


def cut_trial(source):
    """Lift the link copper from every pad 1 on a disposable copy and read native DRC.

    Pad 1 must go open unless other copper of its own net also lies on the land. That copper is listed.
    """
    board=k.LoadBoard(str(source))
    rows={}
    for ref,(first,_,path) in links(board).items():
        lifted=[item for item,_ in path if touches(item,first)]
        assert lifted,ref
        for item in lifted:
            board.Remove(item)
        REMOVED.extend(lifted)
        other=[describe(t) for t in board.GetTracks() if t.GetNetname()==first.GetNetname() and touches(t,first)]
        rows[ref]=dict(link_items_lifted=len(lifted),other_own_net_copper_on_pad_1=other)
    with tempfile.TemporaryDirectory() as scratch:
        copy=Path(scratch)/source.name
        for suffix in ('.kicad_pro','.kicad_dru'):
            shutil.copy(source.with_suffix(suffix),copy.with_suffix(suffix))
        k.SaveBoard(str(copy),board)
        open_pads=drc_open_pads(copy)
    for ref,row in rows.items():
        row['pad_1_reported_open']=any(d.startswith('Pad 1 [') and f' of {ref} ' in d for d in open_pads)
        assert row['pad_1_reported_open']==(not row['other_own_net_copper_on_pad_1']),(ref,row)
    return rows


def verify(board,source):
    _,part=rectifier_copper.package(board)
    assert part['anodes']==('1','3'),'this board has single-anode rectifiers'
    assert board.GetAreaCount()==0,'copper zones are not measured by this check'
    clearance=board.GetDesignSettings().m_MinClearance/1e6
    foil=foil_mm(Path(source))
    lands=[p for ref in rectifier_copper.REFS for p in rectifier_copper.copper_pads(board.FindFootprintByReference(ref)).values()]
    intact=[d for d in drc_open_pads_in_copy(source) if any(f' of {ref} ' in d for ref in rectifier_copper.REFS)]
    assert not intact,intact
    cut=cut_trial(Path(source))
    report={}
    for ref,(first,last,path) in links(board).items():
        net=first.GetNetname()
        segments=[]
        vias=[]
        link_gap=None
        for item,layer in path:
            gap=nearest_other_net(board,item,LAYERS if is_via(item) else (layer,))
            if gap and (link_gap is None or gap['gap_mm']<link_gap['gap_mm']):
                link_gap=gap
            if is_via(item):
                land=min((gap_mm(item.GetEffectiveShape(k.F_Cu),p.GetEffectiveShape(k.F_Cu)) or SEARCH_NM/1e6,
                          f'{p.GetParentFootprint().GetReference()} pad {p.GetNumber()}') for p in lands)
                assert land[0]>=VIA_TO_LAND_MM,(ref,land)
                vias.append(dict(at_mm=mm(item.GetPosition()),drill_mm=item.GetDrillValue()/1e6,pad_mm=item.GetWidth(k.F_Cu)/1e6,
                                 nearest_rectifier_land=land[1],gap_to_land_mm=round(land[0],3)))
                segments.append(dict(via=mm(item.GetPosition()),to_layer=board.GetLayerName(layer)))
            else:
                assert item.GetWidth()>=part['min_track_nm'],(ref,describe(item))
                segments.append(dict(layer=board.GetLayerName(layer),start_mm=mm(item.GetStart()),end_mm=mm(item.GetEnd()),
                                     width_mm=item.GetWidth()/1e6,length_mm=round(item.GetLength()/1e6,3)))
        land_gaps={f'pad {p.GetNumber()} land':nearest_other_net(board,p,(k.F_Cu,)) for p in (first,last)}
        gaps={**land_gaps,'pad 1 to pad 3 copper':link_gap}
        assert all(g['gap_mm']>=clearance for g in gaps.values()),(ref,gaps)
        edges,_=network(board,{net},foil,PLATING_UM)
        tracks=[s for s in segments if 'layer' in s]
        report[ref]=dict(net=net,pad_1_mm=mm(first.GetPosition()),pad_3_mm=mm(last.GetPosition()),
                         track_length_mm=round(sum(s['length_mm'] for s in tracks),3),
                         narrowest_track_mm=min(s['width_mm'] for s in tracks),
                         copper_milliohm_20C=round(1000*resistance(edges,('pin',ref,'1'),('pin',ref,'3')),3),
                         path=segments,vias=vias,smallest_gap_to_other_nets=gaps,cut_trial=cut[ref])
    return dict(board_minimum_clearance_mm=clearance,via_to_land_screen_mm=VIA_TO_LAND_MM,foil_um=round(1000*foil),
                via_plating_um=PLATING_UM,
                method='Shortest routed path by track length. Resistance is the nodal solve over all copper of the net at 20 C, pad centre to pad centre. Gaps are KiCad shape distances to tracks, vias and pads. Arithmetic on layout geometry, not a measurement.',
                rectifiers=report)


if __name__=='__main__':
    source=Path(__file__).resolve().parents[1]/'boards/Renegade_PowerControl.kicad_pcb'
    print(json.dumps(verify(k.LoadBoard(str(source)),source),indent=1))
