"""Identify the actual filled teardrops and associate them with the target copper."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import json
import sys
from shapely import STRtree
from loopviz.io.base import load_board

HERE = Path(__file__).resolve().parent
E = HERE / 'evidence'
BOARDS = ('main', 'power', 'reverb')
sys.path.insert(0, str(HERE.parent / 'return-screen'))
from landmarks import rules

def load(key):
    path, = (HERE.parent/'teardrop-review'/key).glob('*.kicad_pcb')
    b = load_board(path)
    assert not b.warnings and not b.arcs
    sel = json.loads((E/(key+'-selection.json')).read_bytes())
    return path, b, sel

def metal(b, layer):
    for obj in [*b.pads(), *b.vias]:
        if layer in obj.layers and getattr(obj, 'kind', '') != 'np_thru_hole':
            yield obj.net, obj.geom
    for track in b.tracks:
        if layer == track.layer:
            yield track.net, track.geom
    for z in b.zones:
        if layer in z.fills:
            yield z.net, z.fills[layer]

def audit(key):
    path, b, sel = load(key)
    text = path.read_text()
    assert '(rev "B1-T")' in text
    assert text.count('(enabled yes)') >= len(sel['selected'])
    assert text.count('(teardrops\n') == len(sel['selected'])
    assert all(round(v.diameter,5)==0.95 and round(v.drill,5)==0.40 for v in b.vias)
    ring = json.loads(path.with_suffix('.kicad_pro').read_bytes())['board']['design_settings']['rules']['min_via_annular_width']
    assert ring == 0.15
    zones = [z for z in b.zones if z.priority >= 30000]
    assert len(zones) == text.count('(type padvia)') > 0, (key,len(zones),text.count('(type padvia)'))
    selected = {(r['net'], *[round(x,5) for x in r['location']]):r for r in sel['selected']}
    lands = [(x,selected[(x.net,round(x.x,5),round(x.y,5))]) for x in [*b.pads(),*b.vias]
             if (x.net,round(x.x,5),round(x.y,5)) in selected]
    assert len(lands) == len(selected)
    gap, _ = rules(key)
    bylayer = {}
    made = defaultdict(list)
    kinds = Counter()
    narrow = Counter()
    examples = {}
    for zone in zones:
        assert len(zone.fills) == 1
        (layer,g), = zone.fills.items()
        assert g.area > 0
        choices = [(h,r) for h,r in lands if h.net == zone.net and layer in h.layers and h.geom.intersects(g)]
        land, r = max(choices,key=lambda pair: pair[0].geom.intersection(g).area)
        assert land.geom.intersection(g).area > 0
        tracks = [t for t in b.tracks if t.layer==layer and t.net==zone.net and t.width<=0.350001
                  and t.geom.intersects(g) and t.geom.intersects(land.geom)]
        assert tracks, (key, r, layer)
        t = max(tracks,key=lambda t:t.geom.intersection(g).area)
        if layer not in bylayer:
            names, shapes = zip(*metal(b, layer))
            bylayer[layer] = (names, shapes, STRtree(shapes))
        names, shapes, index = bylayer[layer]
        for i in index.query(g.buffer(6).envelope):
            if names[i] == zone.net:
                continue
            required = max(gap.get(zone.net,0),gap.get(names[i],0))
            distance = g.distance(shapes[i])
            assert distance > 0
            if distance + 0.001 < required:
                raise ValueError((key,zone.net,names[i],layer,r['location'],distance,required))
        made[r['id']].append(layer)
        kinds[r['kind']] += 1
        narrow[t.width] += 1
        added = g.difference(land.geom.union(t.geom)).area
        if added > examples.get(r['kind'],{}).get('area',-1):
            examples[r['kind']] = dict(net=zone.net,layer=layer,xy=r['location'],name=r['name'],
                                       area=round(added,6),width=t.width)
    counts = Counter(r['kind'] for r in sel['selected'] if r['id'] in made)
    return dict(pcb_sha256=sha256(path.read_bytes()).hexdigest(),via_count=len(b.vias),
                via_ring_mm=round((0.95-0.40)/2,3),minimum_ring_mm=ring,
                candidate_pad_count=sel['pads'], enabled=len(selected), holes=len(made),
                holes_by_kind=counts,filled=len(zones),shapes_by_kind=kinds,
                widths_mm={str(k):v for k,v in narrow.items()},examples=examples,
                layers_by_id=made)

if __name__ == '__main__':
    assert __debug__
    out = {}
    for name in BOARDS:
        out[name] = a = audit(name)
        print(name, {k:v for k,v in a.items() if k!='layers_by_id'},flush=True)
    f=E/'checks.json'
    result=json.dumps(out,indent=1,sort_keys=True,allow_nan=False)+'\n'
    if sys.argv[1:] == ['--save']:
        f.write_text(result)
    assert f.read_text() == result
