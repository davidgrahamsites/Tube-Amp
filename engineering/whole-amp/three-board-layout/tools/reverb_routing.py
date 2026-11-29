"""Audit the editable Reverb copper and the two known intra-connector spacing exceptions."""
from collections import Counter, defaultdict
from heapq import heappop, heappush
import re

import pcbnew as k

DRY_NETS = {'FX_RETURN', 'MIX_OUT', 'IN_AC'}
CONNECTOR_PAIRS = {
    ref: frozenset({f'PTH pad 1 [{net}] of {ref}', f'PTH pad 2 [GND] of {ref}'})
    for ref, net in [('JR1','FX_RETURN'),('JR5','MIX_OUT')]
}


def check_fault_spacing(native):
    pairs = Counter()
    unresolved = {}
    for violation in native['violations']:
        assert violation['type'] == 'clearance', violation
        description = violation['description']
        assert 'CB124 Tube dry' in description and '2.5000 mm' in description, violation
        pair = frozenset(i['description'] for i in violation['items'])
        assert pair in CONNECTOR_PAIRS.values(), pair
        ref = next(ref for ref, known in CONNECTOR_PAIRS.items() if known == pair)
        actual = float(re.search(r'actual ([0-9.]+) mm',description)[1])
        assert actual >= 0.84
        unresolved[ref] = {'pads':[1,2],'nominal_gap_mm':actual,'required_mm':2.5}
        pairs[pair] += 1
    # Each through-hole pair appears on both copper layers. No new pair is allowed.
    assert all(count <= 2 for count in pairs.values())
    open_counts = Counter()
    returns = set()
    for item in native['unconnected_items']:
        ends = [i['description'] for i in item['items']]
        nets = {re.search(r'\[([^]]+)\]', s)[1] for s in ends}
        assert len(nets) == 1
        net = nets.pop()
        open_counts[net] += 1
        if net == 'GND':
            matches = set(ends) & {'PTH pad 2 [GND] of JR1', 'PTH pad 2 [GND] of JR5'}
            assert len(matches) == 1, ends
            returns.update(matches)
    allowed = {'FX_RETURN':2, 'IN_AC':1, 'MIX_OUT':2, 'GND':2}
    assert all(count <= allowed.get(net,0) for net,count in open_counts.items()), open_counts
    assert len(returns) == open_counts['GND']
    return {'unconnected_by_net':dict(sorted(open_counts.items())), 'unresolved_connector_clearance':unresolved}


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
    assert tracks and not any(t.GetNetname() in DRY_NETS for t in tracks)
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
