"""Read component identity and connector pads with KiCad Python. Never save a board."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import wx
import pcbnew


def capture(file):
    digest=sha256(file.read_bytes()).hexdigest()
    board=pcbnew.LoadBoard(str(file))
    features={}
    for part in board.GetFootprints():
        ref=part.GetReference()
        assert ref and ref not in features
        pads=[dict(n=str(pad.GetNumber()),net=pad.GetNetname(),
                   drill_mm=[pad.GetDrillSize().x/1e6,pad.GetDrillSize().y/1e6])
              for pad in part.Pads() if pad.GetNumber()]
        features[ref]=dict(value=part.GetValue(),footprint=str(part.GetFPIDAsString()),pads=pads)
    assert sha256(file.read_bytes()).hexdigest()==digest
    print('pad_reader.py',file.stem,len(features),flush=True)
    return dict(board_sha256=digest,features=features)


if __name__=='__main__':
    app=wx.App(False)
    folder=Path(__file__).resolve().parents[2]/'three-board-layout/boards'
    rows={p.stem.split('_')[-1]:capture(p) for p in sorted(folder.glob('*.kicad_pcb'))}
    assert set(rows)=={'Main','PowerControl','Reverb'}
    Path(sys.argv[1]).write_text(json.dumps(rows,sort_keys=True,ensure_ascii=False)+'\n')
