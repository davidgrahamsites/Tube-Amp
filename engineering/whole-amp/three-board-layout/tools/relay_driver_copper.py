"""Read the two LM317L current-source cells from actual connected board copper."""
from aux_rail_copper import islands, uid
from copper_path import joined_copper, route_length


def terminals():
    for index, channel in enumerate(("MAIN", "BYPASS")):
        reg = f"U{801 + index}"
        cap = f"C{805 + index}"
        feed, bleed, sense, shunt = (f"R{number + index}" for number in (805, 807, 809, 811))
        yield channel + "_DRIVER_IN", reg + ".3", cap + ".1"
        yield channel + "_DRIVER_IN", reg + ".3", feed + ".2"
        yield channel + "_DRIVER_IN", cap + ".1", bleed + ".1"
        yield channel + "_REG_OUT", reg + ".2", sense + ".1"
        yield channel + "_LED_A", reg + ".1", sense + ".2"
        yield channel + "_LED_A", sense + ".2", shunt + ".1"
        yield "GND", cap + ".2", bleed + ".2"
    yield "CUTOFF_SWITCHED_BUS", "R805.1", "R806.1"


def verify(board):
    groups = islands(board)
    pads = {f"{p.GetParentFootprint().GetReference()}.{p.GetNumber()}": p for p in board.GetPads()}
    connections = list(terminals())
    edges = joined_copper(board, {n for n, _, _ in connections}, .070, 25)
    paths = {}
    for net, first, last in connections:
        a, b = pads[first], pads[last]
        assert a.GetNetname() == b.GetNetname() == net, (net, first, last)
        assert uid(b) in groups[uid(a)], ("open driver path", first, last)
        distance = route_length(edges, ("pin", *first.split(".")), ("pin", *last.split(".")))
        assert distance is not None and distance > 0, (net, first, last)
        paths[f"{first} to {last}"] = distance
    return {"paths_mm": paths, "pin_pairs": len(connections)}
