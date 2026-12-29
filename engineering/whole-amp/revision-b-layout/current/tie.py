"""Read the physical NT630 strip and join its three net names in a local LoopViz copy."""
from dataclasses import replace
import sexpdata as sp
from shapely import Polygon
from adapter import pcb,Track

TIE={'DRIVE_REF','GND','PICKUP_REF'}


def children(node,k):
    return [p for p in node if isinstance(p,list) and str(p[0])==k]


def one(node,key):
    item,=children(node,key)
    return item[1:]


def strip(board):
    root=sp.loads(pcb('reverb').read_text())
    fp,=[p for p in children(root,'footprint') if any(q[1:3]==['Reference','NT630'] for q in children(p,'property'))]
    assert fp[1]=='NetTie:NetTie-3_SMD_Pad2.0mm'
    assert one(fp,'net_tie_pad_groups')==['1, 2, 3']
    assert one(fp,'layer')==['F.Cu']
    p,=children(fp,'fp_poly')
    assert one(p,'layer')==['F.Cu'] and str(one(p,'fill')[0])=='yes'
    assert one(one(p,'stroke'),'width')==[0]
    x,y,*a=one(fp,'at')
    assert not a or a==[0]
    points=[(x+t,y+u) for k,t,u in one(p,'pts') if str(k)=='xy']
    copper=Polygon(points)
    assert abs(copper.area-16.)<1e-6
    pads=board.footprint('NT630').pads
    assert {p.net for p in pads}==TIE and all(copper.intersects(p.geom) for p in pads)
    # The importer reads the pads. It does not include the filled footprint polygon.
    return Track((x-4,y),(x+4,y),2.,'F.Cu','GND',copper)


def join(board,tie):
    def convert(t):
        return replace(t,net='GND') if t.net in TIE else t
    return replace(board,tracks=[convert(t) for t in board.tracks]+[tie],
           arcs=[convert(t) for t in board.arcs],vias=[convert(t) for t in board.vias],
           zones=[convert(t) for t in board.zones],
           footprints=[replace(f,pads=[convert(p) for p in f.pads]) for f in board.footprints])
