"""KiCad 10 adapter. Enable short flares at thin track entries in a new board copy."""
from pathlib import Path
import json
import sys
import pcbnew as k

def select(board):
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()
            if p.GetAttribute() == k.PAD_ATTRIB_PTH and p.GetNetCode() > 0]
    vias = [v for v in board.GetTracks() if isinstance(v, k.PCB_VIA) and v.GetNetCode() > 0]
    ends = {}
    for track in board.GetTracks():
        if not isinstance(track, k.PCB_VIA):
            for xy in (track.GetStart(), track.GetEnd()):
                ends.setdefault(track.GetNetCode(), []).append((xy, track.GetWidth()))
    selected = []
    for part in pads + vias:
        via = isinstance(part, k.PCB_VIA)
        size = part.GetWidth(k.F_Cu) if via else min(part.GetSize().x, part.GetSize().y)
        widths = {w for pos, w in ends.get(part.GetNetCode(), []) if part.HitTest(pos)}
        # Use the 0.30 and 0.35 mm signal classes. Keep the wider feed classes unchanged.
        if not widths or min(widths) > k.FromMM(0.35) or 2 * min(widths) > size:
            continue
        part.SetTeardropsEnabled(True)
        part.SetTeardropMaxTrackWidth(min(0.5, k.FromMM(0.38) / size))
        part.SetTeardropPreferZoneConnections(True)
        part.SetTeardropAllowSpanTwoTracks(False)
        part.SetTeardropMaxLength(k.FromMM(0.65))
        part.SetTeardropMaxWidth(k.FromMM(1.6))
        selected.append(dict(id=part.m_Uuid.AsString(),kind='via' if via else 'pad',
                             net=part.GetNetname(), location=[k.ToMM(part.GetPosition().x), k.ToMM(part.GetPosition().y)],
                             name='via' if via else part.GetParentFootprint().GetReference()+'.'+part.GetNumber(),
                             widths_mm=sorted(k.ToMM(w) for w in widths)))
    return dict(pads=len(pads), vias=len(vias), selected=selected)

if __name__ == '__main__':
    path = Path(sys.argv[1]).resolve()
    if path.parents[1].name != 'teardrop-review' or not __debug__:
        raise SystemExit('Expected a new review copy. Keep checks enabled.')
    assert '(rev "B1")' in path.read_text() and '(teardrops' not in path.read_text()
    board = k.LoadBoard(str(path))
    result = select(board)
    title = board.GetTitleBlock()
    title.SetRevision('B1-T')
    title.SetDate('2026-12-28')
    board.SetTitleBlock(title)
    assert result['selected'] and board.Save(str(path))
    Path(sys.argv[2]).write_text(json.dumps(result, indent=1)+'\n')
    print('native.py', path.stem, len(result['selected']), flush=True)
