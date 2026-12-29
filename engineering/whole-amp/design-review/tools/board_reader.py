"""Read actual copper and pad references in KiCad Python for FB-345. No board saves."""
import hashlib
import json
from pathlib import Path
import sys
import wx
import pcbnew as k

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'three-board-layout'/'tools'))
from copper_path import joined_copper


def xy(v):
    return [round(v.x / 1e6,6),round(v.y / 1e6,6)]


def board_record(path):
    b=k.LoadBoard(str(path))
    features={}
    tracks=[]
    for fp in b.GetFootprints():
        ref=fp.GetReference()
        if ref in features:
            raise ValueError("Repeated reference "+ref)
        features[ref]=dict(value=fp.GetValue(),footprint=str(fp.GetFPIDAsString()),
                           position=xy(fp.GetPosition()),rotation=fp.GetOrientationDegrees(),
                           pads=[dict(n=str(p.GetNumber()),net=p.GetNetname(),xy=xy(p.GetPosition()),
                                      size=xy(p.GetSize()),drill=xy(p.GetDrillSize())) for p in fp.Pads()])
    for t in b.GetTracks():
        via=isinstance(t,k.PCB_VIA)
        kind="via" if via else ("arc" if isinstance(t,k.PCB_ARC) else "straight")
        tracks.append(dict(net=t.GetNetname(),kind=kind,layer=b.GetLayerName(t.GetLayer()),
                           start=xy(t.GetStart()),end=xy(t.GetEnd()),width=None if via else t.GetWidth()/1e6,
                           length=0. if via else t.GetLength()/1e6))
    # Assumptions for the relative DC screen. Never infer as-built plating from this.
    nets={p['net'] for f in features.values() for p in f['pads'] if p['net']}
    box=b.GetBoardEdgesBoundingBox()
    graph=joined_copper(b,nets,.035,20)
    return dict(extent_mm=[xy(box.GetPosition()),xy(box.GetSize())],
                dc_model=dict(foil_mm=.035,plating_um=20,
                thickness_mm=b.GetDesignSettings().GetBoardThickness()/1e6,edges=graph),
                board_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),layers=b.GetCopperLayerCount(),
                zones=len(list(b.Zones())),features=features,tracks=tracks)


if __name__=='__main__':
    app=wx.App(False)
    print("board_reader.py",k.GetBuildVersion(),flush=True)
    src=Path(__file__).resolve().parents[2]/'three-board-layout'/'boards'
    dest=Path(sys.argv[1])
    data={p.stem.split('_')[-1]:board_record(p) for p in sorted(src.glob('*.kicad_pcb'))}
    for name,b in data.items():
        print(name,len(b['features']),len(b['tracks']),b['layers'],b['zones'])
    dest.write_text(json.dumps(data,sort_keys=True)+'\n')
