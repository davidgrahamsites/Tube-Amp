"""Check four auxiliary-supply copper joins. Compare a saved board to its parent for adoption."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import math
import re
from tempfile import TemporaryDirectory

import pcbnew


TERMINALS = {
    '-15V': ('U7.3', 'JC003.1'),
    'U4_FILTERED_IN': ('R802.2', 'C202.1'),
    'U5_FEED_MID': ('R803.2', 'R804.1'),
    'GND': ('U7.1', 'U5.2'),
}


def uid(item):
    return item.m_Uuid.AsString()


def islands(board):
    board.BuildConnectivity()
    connectivity = board.GetConnectivity()
    membership = {}
    for pad in board.GetPads():
        group = frozenset({uid(pad)} | {
            uid(item) for item in connectivity.GetConnectedItems(pad)
            if item.GetClass() == 'PAD'
        })
        membership[uid(pad)] = group
    return membership


def joined(board, groups):
    pads = {f'{fp.GetReference()}.{pad.GetNumber()}': pad
            for fp in board.GetFootprints() for pad in fp.Pads()}
    result = {}
    for net, (first, second) in TERMINALS.items():
        a, b = pads[first], pads[second]
        assert a.GetNetname() == b.GetNetname() == net
        result[net] = uid(b) in groups[uid(a)]
    return result


def compare(previous, current):
    old = pcbnew.LoadBoard(str(previous))
    new = pcbnew.LoadBoard(str(current))
    before, after = islands(old), islands(new)
    assert before.keys() == after.keys()
    assert all(before[key] <= after[key] for key in before)
    assert not any(joined(old, before).values())
    assert all(joined(new, after).values())
    counts = [len(set(groups.values())) for groups in (before, after)]
    assert counts[0] - counts[1] == len(TERMINALS)
    track_ids = {uid(t) for t in old.GetTracks()}
    added = [t for t in new.GetTracks() if uid(t) not in track_ids]
    added_ids = {uid(t) for t in added}
    # Stripping only the new copper S-expressions must restore the entire previous file.
    def keep_existing(match):
        block = match.group()
        return '' if re.search(r'\(uuid "([^"]+)"\)', block)[1] in added_ids else block
    restored = re.sub(r'^\t\((?:segment|via)\n.*?^\t\)\n', keep_existing,
                      current.read_text(), flags=re.M | re.S)
    assert restored == previous.read_text()
    assert {t.GetNetname() for t in added} == TERMINALS.keys()
    routes = {}
    for net, terminals in TERMINALS.items():
        items = [t for t in added if t.GetNetname() == net]
        tracks = [t for t in items if t.GetClass() != 'PCB_VIA']
        vias = [t for t in items if t.GetClass() == 'PCB_VIA']
        # Dimensions returned by KiCad are in nanometres. Use SI for resistance.
        rho = 1.72e-8
        resist = sum(rho * t.GetLength() / (t.GetWidth() * 70e-6) for t in tracks)
        for via in vias:
            barrel_area = math.pi * (via.GetDrillValue() * 1e-9 + 25e-6) * 25e-6
            resist += rho * 0.0016 / barrel_area
        cut = max(tracks, key=lambda t: t.GetLength())
        with TemporaryDirectory() as directory:
            trial_path = Path(directory) / current.name
            modified = re.sub(r'^\t\(segment\n.*?^\t\)\n',
                              lambda m: '' if uid(cut) in m.group() else m.group(),
                              current.read_text(), flags=re.M | re.S)
            assert modified != current.read_text()
            trial_path.write_text(modified)
            trial = pcbnew.LoadBoard(str(trial_path))
            state = joined(trial, islands(trial))
        assert {name for name, connected in state.items() if not connected} == {net}, state
        routes[net] = dict(terminals=terminals, segments=len(tracks), vias=len(vias),
                           new_length_mm=sum(t.GetLength() for t in tracks) / 1e6,
                           widths_mm=sorted({t.GetWidth()/1e6 for t in tracks}),
                           resistance_20C_mohm=resist*1000,
                           resistance_85C_mohm=resist*1000*(1+65*0.00393),
                           removed_track_uuid=uid(cut), joined_after_cut=state)
    return dict(board_sha256=sha256(current.read_bytes()).hexdigest(),
                parent_sha256=sha256(previous.read_bytes()).hexdigest(),
                all_existing_board_items_identical=True, physical_pads=len(before),
                pad_group_counts=counts, copper_foil_um=70, via_plating_assumed_um=25,
                barrel_length_assumed_mm=1.6, routes=routes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent', type=Path)
    parser.add_argument('board', type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.parent, args.board), indent=2))
