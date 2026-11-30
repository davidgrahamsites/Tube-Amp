"""Verify the U5 discharge pads and the 5 V and negative-bias filter connections."""
import pcbnew as k

from copper_path import joined_copper, route_length

CONNECTIONS = (
    ("U5.1", "D209.1", "U5_FILTERED_IN"), ("U5.3", "D209.2", "+5V"),
    ("U5.3", "C207.1", "+5V"), ("U5.2", "C207.2", "GND"),
    ("U5.3", "R215.1", "+5V"), ("U5.2", "R215.2", "GND"),
    ("C27.1", "C28.1", "GND"), ("C27.2", "R39.2", "BIAS_FILTER"),
)


def measure(board):
    diode = board.FindFootprintByReference("D209")
    assert diode.GetFPIDAsString() == "Renegade_Trial:Diodes_B340LA_SMA" and diode.IsFlipped()
    assert diode.GetAttributes() & k.FP_DNP, "D209 is reserved while the logic overvoltage fault is open"
    assert diode.GetValue() == "B340LA"
    retained = board.FindFootprintByReference("D206")
    assert retained.FindPadByNumber("1").GetNetname() == "+12V"
    assert retained.FindPadByNumber("2").GetNetname() == "+5V"
    edges = joined_copper(board, {net for _, _, net in CONNECTIONS}, .070, 25)
    board.BuildConnectivity()
    connectivity = board.GetConnectivity()
    lengths = {}
    for first, last, net in CONNECTIONS:
        terminals = []
        pads = []
        for name in (first, last):
            ref, pin = name.split(".")
            pad = board.FindFootprintByReference(ref).FindPadByNumber(pin)
            assert pad.GetNetname() == net, name
            terminals.append(("pin", ref, pin))
            pads.append(pad)
        members = {item.m_Uuid.AsString() for item in connectivity.GetConnectedItems(pads[0])}
        assert pads[1].m_Uuid.AsString() in members, (first, last)
        length = route_length(edges, *terminals)
        assert length is not None and length > 0, (first, last)
        if last.startswith("D209"):
            assert length < 3, (last, length)
        lengths[first + " to " + last] = round(length, 3)
    return dict(D209_populated=False, primary_discharge_diode="D206 to +12V",
                physical_copper_paths_mm=lengths)
