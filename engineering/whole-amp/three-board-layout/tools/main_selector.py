"""CB-133 on Main. Owns the parts, pin moves, K2 map and local copper of the two-channel buffered selector."""
from collections import Counter
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

R2512, R1206, C1206 = ('Resistor_SMD:R_2512_6332Metric', 'Resistor_SMD:R_1206_3216Metric',
                       'Capacitor_SMD:C_1206_3216Metric')
SOCKET = 'Renegade_Selected:TE_1-2199298-2_DIP8_Socket'
PAD = 'Renegade_Whole:WirePad_1.3mm'
UPPER_MPN = 'CRCW25123M30FKEG'
# Follower pins are (non-inverting input, inverting input, output) of one OPA2134 unit.
CHANNELS = {
    'clean': dict(tag='CLN', raw='CLEAN_OUT', upper=('R901', 'R902', 'R903'), lower=('R904', 'R905'),
                  block='C905', bias='R906', throws=dict(send='R907', normal='R912'), follower=(3, 2, 1)),
    'dirty': dict(tag='DRT', raw='DIRTY_OUT', upper=('R913', 'R914', 'R915'), lower=('R916', 'R917'),
                  block='C906', bias='R918', throws=dict(send='R919', normal='R952'), follower=(5, 6, 7)),
}
BIAS_MPN = 'RC1206FR-071M18L'
BUFFER, SUPPLY = 'U900', {8: '+15V', 4: '-15V'}
DECOUPLING = {'C901': '+15V', 'C902': '-15V'}
# K2 pin numbers. Each pole has a common, a clean throw and a dirty throw. check_pedal_loop compares this
# map with the CB-133 simulation fixture.
POLES = {'send': dict(common=4, clean=6, dirty=8), 'normal': dict(common=13, clean=11, dirty=9)}
BUS = {'send': 'PEDAL_SEND', 'normal': 'PEDAL_NORMAL'}
COIL = {'1': '+12V', '16': 'COIL_CH'}
RAW = sorted(net for c in CHANNELS.values() for net in (c['raw'], c['tag']+'_DIV_N1', c['tag']+'_DIV_N2'))
RULE = 'CB133 raw and series node'
# Pads of earlier footprints that change net on this board: reference -> pad -> (source net, selector net).
MIGRATED = {'K2': {'4': ('FX_SEND', 'PEDAL_SEND'), '6': ('CLEAN_OUT', 'SEL_SEND_CLEAN'),
                   '8': ('DIRTY_OUT', 'SEL_SEND_DIRTY'), '13': ('GND', 'PEDAL_NORMAL'),
                   '9': ('unconnected-(K2-Pad9)', 'SEL_NORMAL_DIRTY'),
                   '11': ('unconnected-(K2-Pad11)', 'SEL_NORMAL_CLEAN')},
            'JM031': {'1': ('FX_SEND', 'CLEAN_OUT')}}
RENAMED = {'JM031': ('FX_SEND', 'CLEAN_OUT')}
# Earlier footprints placed for this layout: reference -> (x mm, y mm, rotation degrees).
MOVED = {'C804': (126.0, 86.8, 0), 'JM015': (135.0, 103.3, 0), 'JM031': (125.4, 103.3, 0), 'R43': (41.5, 15.78, 180)}
# Allowed opens on the original CB-133 placement, before the CB-156 K2 move.
# CLEAN_OUT is three islands: C6 with JM044, JM031 with R901, and the R43 pad. JM044 to JM031 is an insulated lead.
OPEN = {'PEDAL_SEND', 'PEDAL_NORMAL', 'SEL_SEND_CLEAN', 'SEL_SEND_DIRTY', 'SEL_NORMAL_CLEAN', 'SEL_NORMAL_DIRTY',
        'CLEAN_OUT'}
GUARD_X, LINK_Y = (128.5, 129.1), 65.9


def throw_net(pole, channel):
    return f'SEL_{pole.upper()}_{channel.upper()}'


def relay_pins():
    pins = dict(COIL)
    for pole, contacts in POLES.items():
        pins[str(contacts['common'])] = BUS[pole]
        for channel in CHANNELS:
            pins[str(contacts[channel])] = throw_net(pole, channel)
    return pins


def parts():
    """Every footprint added for the selector: reference -> (value, footprint, pad nets)."""
    table = {BUFFER: ('OPA2134PA', SOCKET, {}), 'JM044': ('CLEAN_OUT', PAD, {'1': 'CLEAN_OUT'})}
    for ref, rail in DECOUPLING.items():
        table[ref] = ('100n', C1206, {'1': rail, '2': 'GND'})
    table[BUFFER][2].update({str(pin): rail for pin, rail in SUPPLY.items()})
    for name, c in CHANNELS.items():
        tag = c['tag']
        chain = [c['raw'], tag+'_DIV_N1', tag+'_DIV_N2', tag+'_TAP']
        for ref, a, b in zip(c['upper'], chain, chain[1:]):
            table[ref] = ('3.3M', R2512, {'1': a, '2': b})
        for ref in c['lower']:
            table[ref] = ('221k', R1206, {'1': tag+'_TAP', '2': 'GND'})
        table[c['block']] = ('100n', C1206, {'1': tag+'_TAP', '2': tag+'_IN'})
        table[c['bias']] = ('1.18M', R1206, {'1': tag+'_IN', '2': 'GND'})
        for pole, ref in c['throws'].items():
            table[ref] = ('100', R1206, {'1': tag+'_BUF', '2': throw_net(pole, name)})
        plus, minus, out = c['follower']
        table[BUFFER][2].update({str(plus): tag+'_IN', str(minus): tag+'_BUF', str(out): tag+'_BUF'})
    return table


def membership():
    """Complete schematic membership of every net that the selector owns or lands on."""
    nets = {}
    for ref, (_, _, pads) in parts().items():
        for pad, net in pads.items():
            nets.setdefault(net, set()).add(f'{ref}.{pad}')
    for pad, net in relay_pins().items():
        nets.setdefault(net, set()).add('K2.'+pad)
    nets['CLEAN_OUT'] |= {'C6.2', 'JM031.1', 'R43.1'}
    nets['DIRTY_OUT'] |= {'JM015.1'}
    nets['PEDAL_SEND'] |= {'J3.T', 'JM902.1'}
    nets['PEDAL_NORMAL'] |= {'J4.TN', 'JM902.3'}
    for shared in ('GND', '+12V', 'COIL_CH', '+15V', '-15V'):
        del nets[shared]
    return {net: sorted(members) for net, members in sorted(nets.items())}


def present(board):
    return board.FindFootprintByReference(BUFFER) is not None


def migrate(ref, signature):
    """Apply the declared pin moves to a source-board signature. Any other difference stays visible."""
    value, package, pads = signature
    moves = MIGRATED[ref]
    assert {n: net for n, net, _, _ in pads if n in moves} == {n: old for n, (old, _) in moves.items()}, (ref, pads)
    if ref in RENAMED:
        assert value == RENAMED[ref][0], (ref, value)
        value = RENAMED[ref][1]
    return value, package, sorted((n, moves[n][1] if n in moves else net, dx, dy) for n, net, dx, dy in pads)


def rules(text):
    """The two raw-node spacings from the rules file. They must cover exactly RAW and precede the HV rules."""
    found = {}
    for kind in ('creepage', 'clearance'):
        lines = [l for l in text.splitlines() if l.startswith(f'(rule "{RULE} {kind}"')]
        assert len(lines) == 1, f'The rules file needs one "{RULE} {kind}" rule.'
        line = lines[0]
        assert sorted(set(re.findall(r"[AB]\.NetName == '([^']+)'", line))) == RAW, line
        found[kind+'_mm'] = float(re.search(r'\(constraint '+kind+r' \(min ([\d.]+)mm\)\)', line).group(1))
        assert text.index(line) < text.index('(rule "HV functional copper spacing"')
    assert found == dict(creepage_mm=4.0, clearance_mm=2.5), found
    return found


def _box_gap(a, b):
    dx = max(a.GetLeft()-b.GetRight(), b.GetLeft()-a.GetRight(), 0)
    dy = max(a.GetTop()-b.GetBottom(), b.GetTop()-a.GetBottom(), 0)
    return (dx*dx+dy*dy)**.5/1e6


def _drc(cli, board_path):
    report = board_path.with_suffix('.drc.json')
    subprocess.run([cli, 'pcb', 'drc', '--all-track-errors', '--severity-all', '--format', 'json', '-o', str(report),
                    str(board_path)], check=True, stdout=subprocess.DEVNULL)
    return json.loads(report.read_text())


def _spacing(report):
    return sorted({re.sub(r"\(rule '([^']*)'.*actual ([0-9.]+) mm\)", r'\1: actual \2 mm', v['description'])+' | ' +
                   ' / '.join(i['description'] for i in v['items'])
                   for v in report['violations'] if v['type'] in ('clearance', 'creepage')})


def controls(fn, cli):
    """Deliberate faults on disposable copies. Each must bring back the spacing finding it is aimed at."""
    import pcbnew as k
    def at(x, y): return k.VECTOR2I(k.FromMM(x), k.FromMM(y))
    def r43(board):
        part = board.FindFootprintByReference('R43')
        part.SetOrientationDegrees(0)
        coil = board.FindFootprintByReference('K2').FindPadByNumber('1').GetPosition()
        part.SetPosition(coil+at(3.945,1.18))
    def guard(board):
        next(s for s in board.GetDrawings() if isinstance(s, k.PCB_SHAPE) and s.GetLayer() == k.B_Cu).Move(at(-.5, 0))
    def lane(board):
        moved = [t for t in board.GetTracks() if t.GetNetname() == 'DRT_IN' and
                 t.GetStart().x == t.GetEnd().x == k.FromMM(114.6)]
        assert len(moved) == 1
        moved[0].Move(at(-1.2, 0))
    cases = [('R43_returned_to_the_coil_pin_side', r43, 'K2', 'CLEAN_OUT end beside K2 pin 1'),
             ('divider_guard_moved_0.5mm_toward_the_clean_string', guard, 'Rectangle', 'guard against the clean string'),
             ('dirty_input_lane_moved_1.2mm_toward_PA340', lane, 'PA340_RAIL', 'PA rail 5.5 mm spacing')]
    results = {}
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        shutil.copy(fn.with_suffix('.kicad_pro'), directory)
        shutil.copy(fn.with_suffix('.kicad_dru'), directory)
        (directory/'fp-lib-table').write_text((fn.parent/'fp-lib-table').read_text().replace('${KIPRJMOD}', str(fn.parent)))
        for name, change, marker, purpose in cases:
            board = k.LoadBoard(str(fn))
            change(board)
            k.SaveBoard(str(directory/fn.name), board)
            findings = [f for f in _spacing(_drc(cli, directory/fn.name)) if marker in f]
            assert findings, name
            # KiCad names either of two equally near pads. The receipt keeps the rule and distance only.
            results[name] = dict(expects=purpose, involves=marker, findings=sorted({f.split(' | ')[0] for f in findings}))
        test = k.LoadBoard(str(fn))
        vias = [t for t in test.GetTracks() if isinstance(t,k.PCB_VIA) and t.GetNetname()=='SEL_SEND_CLEAN']
        if vias:
            assert len(vias)==1
            test.Remove(vias[0])
            copy = directory/fn.name
            k.SaveBoard(str(copy),test)
            broken = _drc(cli,copy)
            assert any('SEL_SEND_CLEAN' in str(row) for row in broken['unconnected_items'])
            assert any(row['type']=='track_dangling' and 'SEL_SEND_CLEAN' in str(row) for row in broken['violations'])
            results['clean_send_via_removed'] = dict(open_items=len(broken['unconnected_items']),
                                                     exposed_net='SEL_SEND_CLEAN')
            test.Add(vias[0])
            d = test.FindFootprintByReference('D331')
            a,b = d.FindPadByNumber('1'),d.FindPadByNumber('2')
            na,nb = a.GetNet(),b.GetNet()
            a.SetNet(nb)
            b.SetNet(na)
            k.SaveBoard(str(copy),test)
            reversed_coil = _drc(cli,copy)
            shorts = [r for r in reversed_coil['violations'] if r['type']=='shorting_items'
                      and 'COIL_CH' in str(r) and '+12V' in str(r)]
            assert len(shorts)>=2
            results['flyback_diode_pad_nets_swapped'] = dict(shorts=len(shorts))
    return results


def verify(board, fn, native, cli):
    """Check ownership, K2, rules, measured copper and guards. native is the board's own DRC report."""
    import pcbnew as k
    from copper_path import joined_copper, route_length
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    def pads(ref): return {p.GetNumber(): p.GetNetname() for p in fps[ref].Pads() if p.GetNumber()}
    def xy(point): return [k.ToMM(point.x), k.ToMM(point.y)]
    owned = parts()
    sides = {}
    for ref, (value, package, nets) in owned.items():
        f = fps[ref]
        assert (f.GetValue(), f.GetFPIDAsString(), pads(ref)) == (value, package, nets), ref
        sides[ref] = 'bottom' if f.IsFlipped() else 'top'
    assert {r for r, s in sides.items() if s == 'top'} == {BUFFER, 'JM044'}, sides
    assert pads('K2') == relay_pins()
    for channel in CHANNELS.values():
        bias = fps[channel['bias']]
        assert (bias.GetFieldText('Manufacturer'), bias.GetFieldText('MPN')) == ('YAGEO', BIAS_MPN)
    for ref, (x, y, turn) in MOVED.items():
        assert xy(fps[ref].GetPosition()) == [x, y] and fps[ref].GetOrientationDegrees() == turn, ref
    assert pads('R43') == {'1': 'CLEAN_OUT', '2': 'GND'} and fps['R43'].GetValue() == '10M'
    for c in CHANNELS.values():
        for ref in c['upper']:
            assert fps[ref].GetFieldText('MPN') == UPPER_MPN and fps[ref].GetFieldText('Manufacturer') == 'Vishay', ref
    limits = rules(fn.with_suffix('.kicad_dru').read_text())

    # One resistor land pair: the board surface between the two lands must meet the creepage rule by itself.
    a, b = sorted(fps['R901'].Pads(), key=lambda p: p.GetPosition().y)
    land_gap = k.ToMM(b.GetBoundingBox().GetTop()-a.GetBoundingBox().GetBottom())
    assert land_gap >= limits['creepage_mm'], land_gap

    members = membership()
    local = set(members) | {'+15V', '-15V', 'GND', '+12V', 'COIL_CH'}
    edges = joined_copper(board, local, .035, 20)
    def length(a, b):
        value = route_length(edges, ('pin', *a.split('.')), ('pin', *b.split('.')))
        assert value is not None, (a, b)
        return value
    routes = {}
    for name, c in CHANNELS.items():
        tag, (plus, minus, out) = c['tag'], c['follower']
        u1, u2, u3 = c['upper']
        landing = {'clean': 'JM031.1', 'dirty': 'JM015.1'}[name]
        pairs = [(landing, u1+'.1'), (u1+'.2', u2+'.1'), (u2+'.2', u3+'.1'), (u3+'.2', c['lower'][0]+'.1'),
                 (u3+'.2', c['lower'][1]+'.1'), (u3+'.2', c['block']+'.1'), (c['block']+'.2', c['bias']+'.1'),
                 (c['bias']+'.1', f'{BUFFER}.{plus}'), (f'{BUFFER}.{out}', f'{BUFFER}.{minus}'),
                 *((f'{BUFFER}.{out}', ref+'.1') for ref in c['throws'].values()),
                 (c['lower'][0]+'.2', c['lower'][1]+'.2'), (c['lower'][0]+'.2', c['bias']+'.2')]
        routes[name] = {a+' to '+b: length(a, b) for a, b in pairs}
    routes['clean']['JM044.1 to C6.2'] = length('JM044.1', 'C6.2')
    supply = {a+' to '+b: length(a, b) for a, b in [
        ('JM903.1', 'C901.1'), ('C901.1', f'{BUFFER}.8'), ('JM903.3', f'{BUFFER}.4'), ('C902.1', f'{BUFFER}.4'),
        ('C901.2', 'JM903.2'), ('C902.2', 'R906.2'), ('R906.2', 'R918.2')]}
    assert supply['C901.1 to U900.8'] <= 4 and supply['C902.1 to U900.4'] <= 4, supply

    # Guard between the divider strings: one grounded copper bar, tied at the link end only.
    bars = [s for s in board.GetDrawings() if isinstance(s, k.PCB_SHAPE) and s.GetLayer() in (k.F_Cu, k.B_Cu)]
    assert len(bars) == 1
    bar = bars[0]
    box = bar.GetBoundingBox()
    assert bar.GetLayer() == k.B_Cu and bar.GetNetname() == 'GND' and bar.GetShape() == k.SHAPE_T_RECT and bar.IsSolidFill()
    assert [k.ToMM(box.GetLeft()), k.ToMM(box.GetRight())] == list(GUARD_X)
    ties = [t for t in board.GetTracks() if not isinstance(t, k.PCB_VIA) and t.GetNetname() == 'GND' and
            t.GetLayer() == k.B_Cu and box.Intersects(t.GetBoundingBox())]
    assert ties and all(t.GetStart().y == t.GetEnd().y == k.FromMM(LINK_Y) for t in ties), ties
    string_gap = {}
    for name, c in CHANNELS.items():
        nets = {c['raw'], c['tag']+'_DIV_N1', c['tag']+'_DIV_N2'}
        near = min((_box_gap(box, i.GetBoundingBox()), i.GetNetname())
                   for i in [*board.GetPads(), *board.GetTracks()]
                   if i.GetNetname() in nets and i.IsOnLayer(k.B_Cu))
        assert near[0] >= limits['creepage_mm'], (name, near)
        string_gap[name] = dict(box_gap_mm=round(near[0], 3), net=near[1])
    strings = [min(k.ToMM(p.GetBoundingBox().GetTop()) for r in c['upper'] for p in fps[r].Pads()) for c in CHANNELS.values()]
    ends = [max(k.ToMM(p.GetBoundingBox().GetBottom()) for r in c['upper'] for p in fps[r].Pads()) for c in CHANNELS.values()]
    assert k.ToMM(box.GetTop()) <= min(strings) and k.ToMM(box.GetBottom()) >= max(ends)

    # Guard between the two follower input lanes: a grounded track that spans their shared run.
    def vertical(net):
        runs = [t for t in board.GetTracks() if not isinstance(t, k.PCB_VIA) and t.GetNetname() == net and
                t.GetLayer() == k.B_Cu and t.GetStart().x == t.GetEnd().x]
        run = max(runs, key=lambda t: t.GetLength())
        return k.ToMM(run.GetStart().x), sorted((k.ToMM(run.GetStart().y), k.ToMM(run.GetEnd().y)))
    (xc, yc), (xd, yd) = vertical('CLN_IN'), vertical('DRT_IN')
    shared = [max(yc[0], yd[0]), min(yc[1], yd[1])]
    between = [t for t in board.GetTracks() if not isinstance(t, k.PCB_VIA) and t.GetNetname() == 'GND' and
               t.GetLayer() == k.B_Cu and t.GetStart().x == t.GetEnd().x and min(xc, xd) < k.ToMM(t.GetStart().x) < max(xc, xd)]
    assert len(between) == 1
    span = sorted((k.ToMM(between[0].GetStart().y), k.ToMM(between[0].GetEnd().y)))
    assert span[0] <= shared[0] and span[1] >= shared[1], (span, shared)
    lanes = dict(CLN_IN_x_mm=xc, DRT_IN_x_mm=xd, guard_x_mm=k.ToMM(between[0].GetStart().x), shared_run_y_mm=shared,
                 guard_y_mm=span, CLN_IN_mm=routes['clean']['R906.1 to U900.3'], DRT_IN_mm=routes['dirty']['R918.1 to U900.5'])

    # Honest open list. Nothing outside OPEN may lack copper on a net that the selector owns.
    relay_copper = {}
    routed = any(t.GetNetname() in BUS.values() for t in board.GetTracks())
    if routed:
        for pole, pins in POLES.items():
            common = f'K2.{pins["common"]}'
            end = 'JM902.1' if pole == 'send' else 'JM902.3'
            relay_copper[BUS[pole]] = length(common, end)
            for channel, c in CHANNELS.items():
                relay_copper[throw_net(pole,channel)] = length(f'K2.{pins[channel]}', c['throws'][pole]+'.2')
        relay_copper['COIL_CH'] = length('K2.16','D331.2')
        relay_copper['+12V'] = length('K2.1','D331.1')
        relay_copper['jack_ground'] = length('JM902.4','JM903.2')
    allowed_open = {'CLEAN_OUT'} if routed else OPEN
    owned_nets = set(members)
    waiting = Counter()
    for item in native['unconnected_items']:
        named = {m for i in item['items'] for m in re.findall(r'\[([^\]]+)\]', i['description'])} & owned_nets
        assert named <= allowed_open, item
        waiting.update(named)
    return dict(checkpoint='CB-133 two-channel selector placed on Main', buffer=f'{BUFFER} OPA2134PA in the TE DIP-8 socket',
                added_footprints=sorted(owned), underside=sorted(r for r, s in sides.items() if s == 'bottom'),
                K2_pins=relay_pins(), pin_moves={r: {p: list(m) for p, m in v.items()} for r, v in MIGRATED.items()},
                placed_legacy_parts_mm_deg={r: list(v) for r, v in MOVED.items()},
                upper_divider=dict(mpn=UPPER_MPN, land_gap_mm=round(land_gap, 3)), raw_rules=dict(nets=RAW, **limits),
                channel_copper_mm=routes, supply_copper_mm=supply,
                divider_guard=dict(layer='B.Cu', net='GND', x_mm=list(GUARD_X), y_mm=[k.ToMM(box.GetTop()), k.ToMM(box.GetBottom())],
                                   tied_at_y_mm=LINK_Y, far_end='open', nearest_raw_copper=string_gap),
                input_lane_guard=lanes,
                open_connections=dict(sorted(waiting.items())), routing_complete=False,
                relay_copper_mm=relay_copper, copper_fully_joined=sorted(owned_nets-allowed_open),
                fault_controls=controls(fn, cli))
