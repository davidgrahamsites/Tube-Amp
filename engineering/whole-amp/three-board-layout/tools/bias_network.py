"""Verify the six negative-bias nets and the local return on the Power and Control board."""
from aux_rail_copper import islands, uid

BIAS_NETS = {
    "BIAS_AC": {"JP001.1", "R40.1"},
    "BIAS_DIODE_AC": {"R40.2", "D7.1"},
    "BIAS_RAW": {"D7.2", "C28.2", "R39.1"},
    "BIAS_FILTER": {"R39.2", "C27.2", "R38.1"},
    "BIAS_OUT": {"R38.2", "JP002.1", "RV10.1"},
    "BIAS_MIN": {"RV10.2", "RV10.3", "R503.1"},
}


def verify(board):
    groups = islands(board)
    pads = {f"{p.GetParentFootprint().GetReference()}.{p.GetNumber()}": p for p in board.GetPads()}
    for net, expected in BIAS_NETS.items():
        actual = {name for name, p in pads.items() if p.GetNetname() == net}
        assert actual == expected, (net, actual)
        identifiers = {uid(pads[name]) for name in expected}
        assert all(groups[u] == identifiers for u in identifiers), (net, "open bias connection")
    local = {"C27.1", "C28.1", "R503.2"}
    actual_return = {name for name, p in pads.items() if uid(p) in groups[uid(pads["C28.1"])]}
    assert actual_return == local, ("local bias ground", actual_return)
    return {"connected_nets": sorted(BIAS_NETS), "local_return": sorted(actual_return)}
