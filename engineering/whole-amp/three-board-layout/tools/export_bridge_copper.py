"""Extract the routed rectifier segment network for the auxiliary-supply simulation.

Stored receipts are history and are never rewritten. Pass an older board and a new output path to
read a snapshot. The board selects its own format:

  CB-137  first Schottky routing, no U4 feed pair
  CB-138  U4 feed pair routed, bridge outputs on the reservoir nets
  CB-139  removable bank, negative output on both layers
  CB-144  two-anode trial package, pads 1 and 3 both listed
"""
from pathlib import Path
import hashlib
import json
import sys
import pcbnew as k
from rectifier_copper import bridge_tracks, electrodes, package, verify

MODULE=Path(__file__).resolve().parents[1]
HISTORY={'rectifier-copper.json','rectifier-feed-copper.json','bank-charge-copper.json'}
CURRENT=MODULE/'review/trench-bridge-copper.json'


def run(source=MODULE/'boards/Renegade_PowerControl.kicad_pcb'):
    board=k.LoadBoard(str(source))
    if board.FindFootprintByReference('JC021'):
        # The keyed inputs have two conducting faces. Export the full landed
        # metal for the sheet-resistance solver instead of the old centre lines.
        sys.path.insert(0,str(MODULE.parent/'aux-supply/tools'))
        from bank_foil_geometry import extract
        return dict(geometry='landed-copper', **extract(source))
    paths=verify(board)
    rows=electrodes(board)
    anodes=package(board)[1]['anodes']
    nets={net for pair in rows.values() for net in pair}
    bank='BRIDGE_POS' in nets
    def node(net,pos,layer=k.F_Cu):
        return f'{net}_{pos.x}_{pos.y}'+('_B' if layer==k.B_Cu else '')
    segments=[dict(a=node(t.GetNetname(),t.GetStart(),t.GetLayer()),b=node(t.GetNetname(),t.GetEnd(),t.GetLayer()),
                   length_mm=t.GetLength()/1e6,width_mm=t.GetWidth()/1e6) for t in bridge_tracks(board)]
    vias=[dict(a=node(t.GetNetname(),t.GetPosition()),b=node(t.GetNetname(),t.GetPosition(),k.B_Cu),drill_mm=t.GetDrillValue()/1e6)
          for t in board.GetTracks() if isinstance(t,k.PCB_VIA) and t.GetNetname() in nets]
    pins={}
    numbers=sorted({'2',*anodes})
    refs=[(ref,n) for ref in rows for n in numbers]+[('JC008','1'),('JC009','1')]
    for ref,number in refs:
        p=board.FindFootprintByReference(ref).FindPadByNumber(number)
        pins[f'{ref}.{number}']=node(p.GetNetname(),p.GetPosition())
    if bank:
        # Each tab has two legs on one terminal. Front and back faces are listed for the filled holes.
        for ref in ('JC014','JC015'):
            for i,p in enumerate(sorted(board.FindFootprintByReference(ref).Pads(),key=lambda p:(p.GetPosition().x,p.GetPosition().y))):
                pins[f'{ref}.1 leg {i+1}']=node(p.GetNetname(),p.GetPosition())
                if p.GetNetname()=='BRIDGE_NEG':
                    pins[f'{ref}.1 leg {i+1} back']=node(p.GetNetname(),p.GetPosition(),k.B_Cu)
    ends={s[key] for s in segments for key in ('a','b')}
    assert {v for name,v in pins.items() if 'leg' not in name} <= ends and any(v in ends for name,v in pins.items() if name.startswith('JC014') or not bank)
    midpoint=[t for t in board.GetTracks() if t.GetNetname()=='U4_FEED_MID']
    feed={}
    if midpoint:
        assert {t.GetWidth() for t in midpoint}=={2400000}
        feed=dict(feed_pair_length_mm=sum(t.GetLength() for t in midpoint)/1e6,feed_pair_width_mm=2.4)
    else:
        assert not bank,'only the CB-137 snapshot has no U4 feed pair'
    checkpoint='CB-137' if not midpoint else 'CB-138' if not bank else 'CB-139' if len(anodes)==1 else 'CB-144'
    return dict(**feed,checkpoint=checkpoint,pcb_sha256=hashlib.sha256(Path(source).read_bytes()).hexdigest(),pins=pins,
                tracks=sorted(segments,key=lambda s:(s['a'],s['b'])),**({'vias':vias} if bank else {}),paths_mm=paths)


if __name__=='__main__':
    source=Path(sys.argv[1]) if len(sys.argv)>1 else MODULE/'boards/Renegade_PowerControl.kicad_pcb'
    result=run(source)
    keyed=result.get('geometry')=='landed-copper'
    target=Path(sys.argv[2]) if len(sys.argv)>2 else (MODULE/'review/keyed-bridge-foil.json' if keyed else CURRENT)
    if keyed:
        assert target!=CURRENT
    assert target.name not in HISTORY,'historical simulation copper is kept unchanged'
    target.write_text(json.dumps(result,indent=2)+'\n')
