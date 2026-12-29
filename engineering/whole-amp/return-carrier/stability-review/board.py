"""Map the sealed T05-G filter and its copper to the settled small-signal fixture."""
from pathlib import Path
from hashlib import sha256
import json
import math

HERE = Path(__file__).resolve().parent
G = HERE.parent / 'revision-g'
WHOLE = G.parents[1]
E = G / 'evidence'
NETS = ('DIV', 'SUM_LP', 'LP_IN', 'BIAS5', 'EQ_OUT', 'EQMID', 'AC_P', 'AC_N')
PASSIVES = ('R1 R2 R3 R4 R5 R6 R17 R18 R19 R106 R112 R113 R114 R115 R119 R120 '
            'R175 R176 R177 R178 C1 C2 C3 C4 C5 C6 C7 C8 C9 C10 C11 C121 C122').split()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def board():
    seal = read(E/'seal.json')
    assert seal['revision'] == 'T05-G' and seal['hold'] and not seal['release']
    for name in ['identity.json', 'fine.json', 'fit.json', 'geometry.json', 'electrical.json']:
        assert digest(E/name) == seal['evidence'][name]
    pcb = 'T05_Return.kicad_pcb'
    assert digest(G/'board'/pcb) == seal['files'][pcb] == read(E/'geometry.json')['board_sha256']
    components = read(E/'identity.json')['components']
    assert components['U1']['value'] == 'TLV9152IDR'
    assert ports(components, 'U1') == 'EQ_OUT EQ_OUT LP_IN GND BIAS5 EQMID EQMID VA'.split()
    assert ports(components, 'J7') == ['VP', 'R1_TOP']
    assert ports(components, 'J1') == ['FX_LV_GAIN_OUT', 'GND']
    assert ports(components, 'U2')[9:11] == ['LINP', 'LINN']
    for ref in PASSIVES:
        assert len(components[ref]['pins']) == 2
    return components


def ports(parts, ref):
    pins = parts[ref]['pins']
    return [pins[str(i + 1)] for i in range(len(pins))]


def shunts(parts):
    """Estimate the area facing the nearest reference plane. Do not claim a field solution."""
    layout = read(E/'fine.json')
    library = read(E/'fit.json')['library']
    stack = read(E/'geometry.json')['stack_mm']
    distance = {layer:stack[i][2] for layer,i in [(0,1), (2,3), (5,11), (7,13)]}
    area = {net:0. for net in NETS}
    for net,layer,width,start,end in layout['tracks']:
        if net in area:
            area[net] += width * math.dist(start,end) / distance[layer]
    for row in parts.values():
        if not set(row['pins'].values()).intersection(area):
            continue
        for pad in library[row['footprint']]['pads']:
            net = row['pins'].get(pad[0])
            if net in area:
                area[net] += pad[3]*pad[4]/distance[0]
    return {n:round(v*0.0088541878128*4.2, 6) for n,v in area.items()}


def fixture(parts, stray, va, vp, source, loaded):
    """Retain both active followers. Bound a pair of steady PLAY loads and a source change."""
    deck = ['T05-G local return stability', '.temp 25',
            '.options reltol=1e-5 abstol=1e-12 vntol=1e-8 method=trap',
            f'Vva VA 0 {va}', f'Vvp VP 0 {vp}', 'Vj7 VP R1_TOP 0',
            f'Rsource FX_LV_GAIN_OUT 0 {source}', 'Vlin U2bias 0 3']
    settings = {'C6':'20p', 'C9':'48p', 'C10':'1.65u' if loaded else '1.35u',
                'C11':'1.65u' if loaded else '1.35u'}
    for ref in PASSIVES:
        raw = settings.get(ref,parts[ref]['value'])
        value = {'4M7':'4.7meg', '43k2':'43.2k'}.get(raw,raw)
        a,b = ['0' if x=='GND' else x for x in ports(parts,ref)]
        deck.append(f'{ref} {a} {b} {value}')
    for i in range(1,5):
        name = f'K{i}'
        a,b = ports(parts,name)[2:4]
        deck.append(f'R{name} {a} {b} {0.7 if i<=2 else 12.5}')
    for n in ('LINP','LINN'):
        deck.append(f'R{n} {n} U2bias {48000 if loaded else 72000}')
    for net,pf in stray.items():
        deck.append(f'Cpcb{net} {net} 0 {pf*(2 if loaded else 1)}p')
    if loaded:
        deck.extend(['Cprobe1 EQMID 0 15p', 'Cprobe2 EQ_OUT 0 15p'])
    return deck

def trial(deck, vp, variant, heavy):
    """Seed the TI limiter DC Newton solve as in E. Do not use initial conditions."""
    assert variant in ('G', 'feedback', 'bypass')
    out = deck+[f'.nodeset v(xa.clamp)={vp/2} v(xb.clamp)={vp/2}']
    if variant=='feedback':
        # Split U1 pins 6 and 7. Retain all existing loads on pin 7, including its shunt.
        out += ['Rfb EQMID FB 499', 'Rleg FB COMP 499', 'Cleg COMP 0 2.2n',
                'Cfbpin FB 0 %dp' % (6 if heavy else 3)]
    if variant=='bypass':
        out += ['Cby BIAS5 0 47p']
    return out

