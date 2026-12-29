"""Read only the Main parts, terminal nets and copper rectangles used here."""
import re

REFS = ('R909', 'R910', 'R911')
NETS = ('FX_TRIM', 'FX_FB', 'FX_TAP', 'FX_LV_GAIN_OUT')


def read_board(path, parts):
    text = path.read_text()
    rows, copper = {}, {}
    # KiCad 10 uses the net name itself in each pad record.
    for fp in text.split('(footprint ')[1:]:
        body = fp.split('\n\t)')[0]
        label = re.search(r'\(property "Reference" "([^"]+)"', body)
        if not label:
            continue
        ref = label[1]
        pads = body.split('(pad "')[1:]
        nets = [m[1] for pad in pads if (m := re.search(r'\(net "([^"]+)"', pad))]
        if ref in REFS + ('RV901', 'U901') or any(n in NETS for n in nets):
            assert ref not in rows
            rows[ref] = (re.search(r'\(property "Value" "([^"]+)"', body)[1], nets)
        if ref not in REFS:
            continue
        assert body.split('"')[1] == 'Resistor_SMD:R_0603_1608Metric'
        assert len(pads) == 2
        centers = []
        for i, pad in enumerate(pads, 1):
            assert pad.startswith(f'{i}" smd roundrect') and '(layers "F.Cu" "F.Mask" "F.Paste")' in pad
            assert '(roundrect_rratio 0.25)' in pad
            x, y = map(float, re.search(r'\(at ([-.0-9]+) ([-.0-9]+)', pad).groups())
            size = list(map(float, re.search(r'\(size ([.0-9]+) ([.0-9]+)\)', pad).groups()))
            assert size == [0.8, 0.95] and y == 0
            centers.append(x)
        assert centers == [-0.825, 0.825]
        copper[ref] = dict(length_mm=size[0], width_mm=size[1], pitch_mm=centers[1]-centers[0])
    for i, ref in enumerate(REFS):
        value, nets = rows[ref]
        assert value.endswith('k') and float(value[:-1])*1000 == int(parts[ref]['ohm'])
        assert nets == list(NETS[i:i+2])
    assert rows['RV901'] == ('5k', ['FX_TRIM', 'GND', 'GND'])
    assert rows['U901'][0] == 'OPA134PA'
    assert [rows['U901'][1][k-1] for k in (2, 4, 6, 7)] == ['FX_FB', '-15V', 'FX_LV_GAIN_OUT', '+15V']
    nodes = {n: sorted(ref for ref, (_, nets) in rows.items() if n in nets) for n in NETS}
    assert list(nodes.values()) == [['R909','RV901'], ['R909','R910','U901'],
                                   ['R910','R911'], ['JM906','R911','U901']]
    return dict(terms=nodes, pads=copper)
