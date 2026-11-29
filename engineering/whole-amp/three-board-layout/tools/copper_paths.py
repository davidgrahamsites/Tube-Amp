"""Measure continuity along native tracks and plated barrels at their centre lines."""
from collections import defaultdict
from heapq import heappop, heappush

import pcbnew as k


def track_graph(board, tracks, include_barrels=True):
    graph = defaultdict(list)
    pads = defaultdict(list)
    thickness = board.GetDesignSettings().GetBoardThickness()/1e6

    def node(net, pos, layer):
        return net, pos.x, pos.y, layer

    def join(a, b, length):
        graph[a].append((b,length))
        graph[b].append((a,length))

    for fp in board.GetFootprints():
        for pad in fp.Pads():
            nodes = [node(pad.GetNetname(),pad.GetPosition(),layer) for layer in (k.F_Cu,k.B_Cu) if pad.IsOnLayer(layer)]
            pads[fp.GetReference(),pad.GetNumber()].extend(nodes)
            if include_barrels and len(nodes)==2 and pad.GetDrillSize().x:
                join(*nodes,thickness)
    for track in tracks:
        net = track.GetNetname()
        if isinstance(track,k.PCB_VIA):
            join(node(net,track.GetPosition(),k.F_Cu),node(net,track.GetPosition(),k.B_Cu),thickness)
        else:
            join(node(net,track.GetStart(),track.GetLayer()),node(net,track.GetEnd(),track.GetLayer()),track.GetLength()/1e6)
    return pads,graph


def shortest(pads,network,a,b):
    queue = [(0,n) for n in pads[a]]
    seen = set()
    while queue:
        length,n = heappop(queue)
        if n in pads[b]:
            return round(length,3)
        if n in seen:
            continue
        seen.add(n)
        for target,cost in network[n]:
            if target not in seen:
                heappush(queue,(length+cost,target))
    raise ValueError(f'Missing routed path: {a} to {b}')
