"""Extract the routed rectifier segment network for the auxiliary-supply simulation.

The CB-137 and CB-138 receipts are history and are never rewritten. Pass an older board and an
output path to read a snapshot.
"""
from pathlib import Path
import hashlib
import json
import sys
import pcbnew as k
from rectifier_copper import electrodes, verify

MODULE=Path(__file__).resolve().parents[1]

HISTORY={'rectifier-copper.json','rectifier-feed-copper.json'}

def run(source=MODULE/'boards/Renegade_PowerControl.kicad_pcb'):
    board=k.LoadBoard(str(source))
    paths=verify(board)
    ELECTRODES=electrodes(board)
    nets={net for pair in ELECTRODES.values() for net in pair}
    current='BRIDGE_POS' in nets
    def node(net,pos,layer=k.F_Cu):
        return f'{net}_{pos.x}_{pos.y}'+('_B' if layer==k.B_Cu else '')
    segments=[]
    vias=[]
    for t in board.GetTracks():
        net=t.GetNetname()
        if isinstance(t,k.PCB_VIA):
            if net in nets:
                vias.append(dict(a=node(net,t.GetPosition()),b=node(net,t.GetPosition(),k.B_Cu),drill_mm=t.GetDrillValue()/1e6))
        elif net in nets and t.GetWidth()>=1600000:
            segments.append(dict(a=node(net,t.GetStart(),t.GetLayer()),b=node(net,t.GetEnd(),t.GetLayer()),
                                 length_mm=t.GetLength()/1e6,width_mm=t.GetWidth()/1e6))
    pins={}
    refs=[(ref,i) for ref in ELECTRODES for i in (2,3)]+[('JC008',1),('JC009',1)]
    for ref,num in refs:
        p=board.FindFootprintByReference(ref).FindPadByNumber(str(num))
        pins[f'{ref}.{num}']=node(p.GetNetname(),p.GetPosition())
    if current:
        # Each tab has two legs on one terminal. Front and back faces are listed for the filled holes.
        for ref in ('JC014','JC015'):
            for i,p in enumerate(sorted(board.FindFootprintByReference(ref).Pads(),key=lambda p:(p.GetPosition().x,p.GetPosition().y))):
                pins[f'{ref}.1 leg {i+1}']=node(p.GetNetname(),p.GetPosition())
                if p.GetNetname()=='BRIDGE_NEG':
                    pins[f'{ref}.1 leg {i+1} back']=node(p.GetNetname(),p.GetPosition(),k.B_Cu)
    ends={s[key] for s in segments for key in ('a','b')}
    assert {v for name,v in pins.items() if 'leg' not in name} <= ends and any(v in ends for name,v in pins.items() if name.startswith('JC014') or not current)
    midpoint=[t for t in board.GetTracks() if t.GetNetname()=='U4_FEED_MID']
    assert midpoint and {t.GetWidth() for t in midpoint}=={2400000}
    return dict(feed_pair_length_mm=sum(t.GetLength() for t in midpoint)/1e6,feed_pair_width_mm=2.4,checkpoint='CB-139' if current else 'CB-138',pcb_sha256=hashlib.sha256(Path(source).read_bytes()).hexdigest(),pins=pins,
                tracks=sorted(segments,key=lambda s:(s['a'],s['b'])),**({'vias':vias} if current else {}),paths_mm=paths)

if __name__=='__main__':
    source=Path(sys.argv[1]) if len(sys.argv)>1 else MODULE/'boards/Renegade_PowerControl.kicad_pcb'
    target=Path(sys.argv[2]) if len(sys.argv)>2 else MODULE/'review/bank-charge-copper.json'
    assert target.name not in HISTORY,'historical simulation copper is kept unchanged'
    target.write_text(json.dumps(run(source),indent=2)+'\n')
