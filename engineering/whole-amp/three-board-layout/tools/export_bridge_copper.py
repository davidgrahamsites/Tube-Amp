"""Extract the routed rectifier segment network for the auxiliary-supply simulation."""
from pathlib import Path
import hashlib
import json
import pcbnew as k
from rectifier_copper import ELECTRODES, verify

MODULE=Path(__file__).resolve().parents[1]

def run():
    source=MODULE/'boards/Renegade_PowerControl.kicad_pcb'
    board=k.LoadBoard(str(source))
    paths=verify(board)
    nets={net for pair in ELECTRODES.values() for net in pair}
    def node(net,pos):
        return f'{net}_{pos.x}_{pos.y}'
    segments=[]
    for t in board.GetTracks():
        net=t.GetNetname()
        if net in nets and t.GetWidth()>=1600000:
            segments.append(dict(a=node(net,t.GetStart()),b=node(net,t.GetEnd()),
                                 length_mm=t.GetLength()/1e6,width_mm=t.GetWidth()/1e6))
    pins={}
    refs=[(ref,i) for ref in ELECTRODES for i in (2,3)]+[('JC008',1),('JC009',1)]
    for ref,num in refs:
        p=board.FindFootprintByReference(ref).FindPadByNumber(str(num))
        pins[f'{ref}.{num}']=node(p.GetNetname(),p.GetPosition())
    assert set(pins.values()) <= {s[key] for s in segments for key in ('a','b')}
    midpoint=[t for t in board.GetTracks() if t.GetNetname()=='U4_FEED_MID']
    assert midpoint and {t.GetWidth() for t in midpoint}=={2400000}
    return dict(feed_pair_length_mm=sum(t.GetLength() for t in midpoint)/1e6,feed_pair_width_mm=2.4,checkpoint='CB-138',pcb_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),pins=pins,
                tracks=sorted(segments,key=lambda s:(s['a'],s['b'])),paths_mm=paths)

if __name__=='__main__':
    (MODULE/'review/rectifier-feed-copper.json').write_text(json.dumps(run(),indent=2)+'\n')
