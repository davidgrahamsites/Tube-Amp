"""Audit the editable Reverb copper and the recovered signal interface."""
from collections import defaultdict
from heapq import heappop, heappush

import pcbnew as k

RECOVERED_PORT = 'PA_RETURN_TO_MIX'
HEADERS = {'JR1': ('1766770', 2, RECOVERED_PORT), 'JR5': ('1766783', 3, 'MIX_OUT')}


def check_interface(board, native):
    assert not native['violations'] and not native['unconnected_items'], native
    pads = defaultdict(set)
    for pad in board.GetPads():
        pads[pad.GetNetname()].add((pad.GetParentFootprint().GetReference(), pad.GetNumber()))
    assert 'FX_RETURN' not in pads
    assert pads[RECOVERED_PORT] == {('JR1','1'), ('C601','1'), ('R612','1')}
    assert pads['IN_AC'] == {('C601','2'), ('R601','1')}
    assert pads['MIX_OUT'] == {('R612','2'), ('R618','2'), ('JR5','1')}
    connector_checks = {}
    for ref, (part, count, signal) in HEADERS.items():
        fp = board.FindFootprintByReference(ref)
        pins = {p.GetNumber():p for p in fp.Pads()}
        expected = {'1':signal, '2':'GND'}
        if count == 3:
            expected['3'] = ''
        assert {n:p.GetNetname() for n,p in pins.items()} == expected
        library = 'Connector_Phoenix_GMSTB:'
        name = f'PhoenixContact_GMSTBVA_2,5_{count}-G-7,62_1x0{count}_P7.62mm_Vertical'
        assert fp.GetValue() == part and fp.GetFPIDAsString() == library + name
        for pad in pins.values():
            assert pad.GetDrillSize() == k.VECTOR2I(1400000,1400000)
            assert pad.GetSize() == k.VECTOR2I(2100000,3600000)
        gaps = []
        for i in range(1,count):
            left, right = [pins[str(n)].GetBoundingBox() for n in (i,i+1)]
            # Axis-aligned rectangles give the nominal copper distance on this footprint.
            gap = max(left.GetLeft()-right.GetRight(),right.GetLeft()-left.GetRight(),
                      left.GetTop()-right.GetBottom(),right.GetTop()-left.GetBottom()) / 1e6
            assert abs(gap-5.52)<0.001, (ref,gap)
            gaps.append(gap)
        connector_checks[ref] = dict(header=part, plug='1766990' if count==2 else '1767012',
                                     pins=expected, adjacent_pad_gap_mm=gaps, drill_mm=1.4)
    return {'unconnected_by_net':{}, 'dry_interface_connectors':connector_checks}


def local_copper(board):
    graph = defaultdict(list)
    local = defaultdict(list)
    pads = {}
    thickness = board.GetDesignSettings().GetBoardThickness() / 1e6
    def edge(a, b, length):
        graph[a].append((b, length))
        graph[b].append((a, length))
    def node(net, position, layer):
        return net, position.x, position.y, layer
    for f in board.GetFootprints():
        for pad in f.Pads():
            nodes = [node(pad.GetNetname(), pad.GetPosition(), layer)
                     for layer in (k.F_Cu, k.B_Cu) if pad.IsOnLayer(layer)]
            if len(nodes) == 2 and pad.GetDrillSize().x:
                edge(*nodes, thickness)
            pads[(f.GetReference(), pad.GetNumber())] = nodes
    tracks = list(board.GetTracks())
    assert {RECOVERED_PORT, 'MIX_OUT', 'IN_AC'} <= {t.GetNetname() for t in tracks}
    for t in tracks:
        if isinstance(t, k.PCB_VIA):
            edge(node(t.GetNetname(), t.GetPosition(), k.F_Cu),
                 node(t.GetNetname(), t.GetPosition(), k.B_Cu), thickness)
        else:
            edge(node(t.GetNetname(), t.GetStart(), t.GetLayer()),
                 node(t.GetNetname(), t.GetEnd(), t.GetLayer()), t.GetLength()/1e6)

            required_width = 650000 if t.GetNetname() == 'GND' else 800000
            required_layer = k.B_Cu if t.GetNetname() == 'GND' else k.F_Cu
            if t.IsLocked() and t.GetWidth() == required_width and t.GetLayer() == required_layer:
                a=node(t.GetNetname(), t.GetStart(), required_layer)
                b=node(t.GetNetname(), t.GetEnd(), required_layer)
                local[a].append((b,t.GetLength()/1e6))
                local[b].append((a,t.GetLength()/1e6))

    def shortest(a, b, network):
        # Reference distances terminate at pad centres. Real plated barrels join the two layers.
        queue = [(0, n) for n in pads[a]]
        seen = set()
        while queue:
            length, n = heappop(queue)
            if n in pads[b]:
                return round(length, 3)
            if n in seen:
                continue
            seen.add(n)
            for target, cost in network[n]:
                if target not in seen:
                    heappush(queue, (length+cost, target))
        raise ValueError(f'Missing routed path: {a} to {b}')

    paths = {}
    def measure(a,b,limit):
        key = '.'.join(a)+' to '+'.'.join(b)
        paths[key] = shortest(a,b,graph)
        assert shortest(a,b,local) == paths[key], key
        assert paths[key] <= limit, (key,paths[key],limit)
    for i in range(3):
        chip = 'U'+str(10+i)
        pos = 'C'+str(610+2*i)
        neg = 'C'+str(611+2*i)
        measure((chip,'8'), (pos,'1'), 5)
        measure((chip,'4'), (neg,'2'), 5)
        measure((pos,'2'), (neg,'1'), 18)
    measure(('K3','1'), ('D341','1'), 5)
    measure(('K3','16'), ('D341','2'), 5)
    # The three locked capacitor returns must be distinct local links.
    for i in range(3):
        start = pads['C'+str(610+2*i),'2'][-1]
        reached, work = {start}, [start]
        while work:
            n = work.pop()
            for other, _ in local[n]:
                if other not in reached:
                    reached.add(other)
                    work.append(other)
        for j in range(3):
            end = pads['C'+str(611+2*j),'1'][-1]
            assert (end in reached) == (i==j)
    return {'pad_centre_path_mm': paths,
            'shortest_paths_verified_on_locked_local_copper': True,
            'separate_back_layer_ground_pair_width_mm': 0.65,
            'front_layer_rail_and_flyback_width_mm': 0.8,
            'segments': sum(not isinstance(t,k.PCB_VIA) for t in tracks),
            'vias': sum(isinstance(t,k.PCB_VIA) for t in tracks),
            'length_mm': round(sum(t.GetLength()/1e6 for t in tracks if not isinstance(t,k.PCB_VIA)),3)}
