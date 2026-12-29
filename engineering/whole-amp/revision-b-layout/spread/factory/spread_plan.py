"""Only the selected tracks change. Retain the filled mating board as the source."""
from collections import Counter
from pathlib import Path
import re
import sys
from uuid import uuid5, NAMESPACE_URL

HERE = Path(__file__).resolve().parent
LAYOUT = HERE.parents[1]
RESULT = HERE.parent / "evidence"
MATE = LAYOUT / "mating"
sys.path.insert(0,str(MATE / "factory"))
from work import OUT, PLAN, SOURCE, E, read, sha

BASE = "e019304bd437785e4ca3f3e36a5b98c1b9b7a3e138577d4f1411e5b2bcddda9f"
SEGMENT = re.compile(r"\n\t\(segment\b.*?\n\t\)", re.S)


def lines(net, layer, width, points):
    for a,b in zip(points,points[1:]):
        assert a!=b and (a[0]==b[0] or a[1]==b[1] or abs(abs(a[0]-b[0])-abs(a[1]-b[1]))<1.e-6)
        yield [net,layer,*a,*b,width]


def changes():
    src = read(OUT / "checks.json")
    assert src["audit"]["board_hash"]==BASE
    assert sha(PLAN)==src["inputs"]["layout.json"]
    old = read(PLAN)
    current = old["tracks"]
    alt = read(OUT / "alternative.json")
    assert alt["checked_board"]==BASE
    removed = list(alt["replaced"])+[t for t in current if t[0] in ("HV_MID_A","HV_MID_B","B_RECT")
                                  or (t[0]=="HV_B" and t[1]==2)]
    keep = [t for t in current if t not in removed]
    changed = list(alt["alternative"])
    for f in (0,7):
        changed.extend(lines("HV_MID_A",f,6.8,[(203.32,9.15),(209.65,9.15)]))
        changed.extend(lines("HV_MID_B",f,8.4,[(199.22,37.9),(203.35,37.9)]))
    changed.extend(lines("HV_B",4,.9,[(246.2,29.),(245.5,28.3),(237.5,28.3)]))
    changed.extend(lines("HV_B",4,2.,[(237.5,28.3),(232.9,28.3),(223.6,37.6),(223.6,39.6)]))
    changed.extend(lines("B_RECT",5,2.,[(183.,7.2),(179.4,10.8)]))
    changed.extend(lines("B_RECT",5,.9,[(179.4,10.8),(174.,16.2),(166.4,16.2)]))
    changed.extend(lines("B_RECT",5,2.,[(178.8,39.6),(178.2,39.),(178.2,35.8)]))
    changed.extend(lines("B_RECT",5,.9,[(178.2,35.8),(176.6,34.2),(176.6,21.4),(174.,18.8),(174.,16.2)]))
    assert len(removed)==18 and len(keep)+len(removed)==len(current)
    return removed,changed,dict(old,tracks=keep+changed)


def parse(s,layers):
    name = re.search(r'\(net "([^"]+)"\)',s)[1]
    layer = layers.index(re.search(r'\(layer "([^"]+)"\)',s)[1])
    coords = [float(x) for f in ("start","end","width") for x in
              re.search(r"\("+f+r" ([^)]*)\)",s)[1].split()]
    return [name,layer]+coords


def block(row,layers):
    n,k,x,y,u,v,w = row
    identifier = uuid5(NAMESPACE_URL,"renegade/spread/"+str(row))
    return (f'\n\t(segment\n\t\t(start {x:g} {y:g})\n\t\t(end {u:g} {v:g})\n'
            f'\t\t(width {w:g})\n\t\t(layer "{layers[k]}")\n\t\t(net "{n}")\n'
            f'\t\t(uuid "{identifier}")\n\t)')


def replacement(path):
    assert sha(path) in (BASE, read(OUT / "checks.json")["replay_byte_match_before_refill"]["power/"+SOURCE.name])
    text = path.read_text()
    layers = read(OUT / "power-geometry.json")["layers"]
    removed,changed,_ = changes()
    entries = Counter(tuple(r) for r in removed)
    assert len(entries)==len(removed)
    def edit(m):
        row = tuple(parse(m[0],layers))
        if entries[row]:
            entries[row] -= 1
            return ""
        return m[0]
    revised,num = SEGMENT.subn(edit,text)
    assert num==1011 and not +entries
    place = SEGMENT.search(revised).start()
    text2 = revised[:place]+"".join(block(row,layers) for row in changed)+revised[place:]
    assert SEGMENT.sub("",text)==SEGMENT.sub("",text2)
    return text2

