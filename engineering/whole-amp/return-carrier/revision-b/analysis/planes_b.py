"""Calculate the T05-B return and supply paths at the actual control terminals."""
from itertools import combinations_with_replacement
from pathlib import Path
import gc
import sys
from unittest.mock import patch
import numpy as np
import pyamg
from scipy.sparse.linalg import cg
import native_b as native
from native_b import E, BOARD, base, read, sha
import rail_grid as grid

# Keep the package power legs equipotential within each bridge. Include both banks of bypass parts.
BYPASS = ("C20", "C21", "C23", "C24", "C25", "C26")
LABELS = {
    "GND": ["U2.22+U2.25+U2.28+U2.33", "C17.2", "C18.2", "J2.2", "U1.4",
            "R2.2", "C2.2", "R10.2", "R12.2", "R15.2", "R16.2", "J5.2"]
            + [k + ".2" for k in BYPASS],
    "BENCH_15V": ["U2.18+U2.19", "J2.1", "U1.8", "U2.17", "U2.31+U2.32",
                  "R1.1", "R8.1", "R9.1", "R13.1", "J4.1"] + [k + ".1" for k in BYPASS],
}


def network(board, plane, h):
    terms = []
    names = LABELS[plane]
    for label in names:
        pads = [p for ref in label.split("+") for p in board.find_pads(*ref.split("."))]
        assert len(pads) == len(label.split("+")) and {p.net for p in pads} == {plane}
        terms.append(base.ports.TerminalSpec(label, pads))
    net = base.ports.build_network(board, {plane}, terms, base.settings(1., h, 15))
    assert all(h > .08 and w.startswith("narrowest loop track") for w in net.warnings), net.warnings
    nodes = [net.terminals[k] for k in names]
    assert len(set(nodes)) == len(names)
    print("planes_b.py grid", plane, h, net.n_nodes, len(net.g), len(nodes), flush=True)
    return net, nodes


def responses(net, nodes):
    a, count = grid.laplace(net, nodes)
    np.random.seed(11408)
    method = pyamg.ruge_stuben_solver(a, strength=("classical", {"theta": .2}),
                                      max_levels=19, max_coarse=96)
    pre = method.aspreconditioner()
    volts = np.empty((len(nodes)-1, net.n_nodes))
    errors = []
    rhs = np.zeros(net.n_nodes)
    rhs[nodes[0]] = 1.
    for i, k in enumerate(nodes[1:]):
        rhs[k] = -1.
        v, status = cg(a, rhs, M=pre, rtol=1.e-10, atol=1.e-15, maxiter=450)
        error = float(abs(a @ v - rhs).max())
        assert status == 0 and error < 1.e-6, (i, status, error)
        volts[i] = v
        rhs[k] = 0.
        errors.append(error)
        print("planes_b.py load", i+1, "of", len(nodes)-1, f"{error:.2e}", flush=True)
    return volts, count, max(errors)


def collect(net, xyz, location, volts, resistance):
    pairs = list(combinations_with_replacement(range(len(resistance)), 2))
    bins = np.zeros((len(xyz), len(pairs)))
    for start in range(0, len(net.g), 130000):
        pos = slice(start, start+130000)
        delta = volts[:, net.a[pos]] - volts[:, net.b[pos]]
        for k, (i, j) in enumerate(pairs):
            watts = net.g[pos] * delta[i] * delta[j] * (1 if i == j else 2)
            bins[:, k] += np.bincount(location[pos], weights=watts, minlength=len(xyz))
    reference = np.array([resistance[i, i] if i == j else resistance[i, j]+resistance[j, i]
                          for i, j in pairs])
    err = float(np.max(abs(bins.sum(axis=0) - reference)))
    assert err < max(1.e-10, 1.e-5*np.max(resistance))
    return pairs, np.column_stack((xyz, bins)), err


def solve(board, plane, pitch):
    net, nodes = network(board, plane, pitch)
    location, xyz = grid.compact(net)
    values, count, error = responses(net, nodes)
    gc.collect()
    r = values[:, nodes[0], None] - values[:, nodes[1:]]
    symmetry = float(np.max(abs(r-r.T)))
    assert symmetry < 1.e-7 and np.linalg.eigvalsh(r).min() > 0
    pairs, cells, loss = collect(net, xyz, location, values, r)
    labels = LABELS[plane]
    item = dict(net=plane, anchor=labels[0], sinks=labels[1:], grid_mm=pitch, residual=error,
                nodes=net.n_nodes, warnings=net.warnings, components=count, reciprocity_ohm=symmetry,
                conservation_ohm=loss, rows=len(cells), terminal_ohm=r.tolist(), elements=pairs)
    return item, cells


def run(cache, plane, thin, pitch, check):
    root = cache / "carrier-b" / "carrier-current"
    root.mkdir(parents=True, exist_ok=True)
    key = "rail-{}-{}-{}".format(plane, "thin" if thin else "nominal", round(pitch*1000))
    path = root / (key+".json")
    dev, _, _ = native.build(thin)
    doc = native.basis([__file__, grid.__file__], thin)
    meta, table = solve(dev, plane, pitch)
    doc["groups"][plane] = meta
    with patch.object(base, "E", root):
        base.save(key, doc, {plane: table}, check)
    stamp = read(path)
    assert stamp["board"] == sha(BOARD) and stamp["cells_sha256"] == sha(path.with_suffix(".npz"))
    if check:
        assert read(E / path.name) == stamp
    else:
        (E / path.name).write_bytes(path.read_bytes())
    print("planes_b.py", key, "verified" if check else "saved", meta["rows"], meta["conservation_ohm"], flush=True)


if __name__ == "__main__":
    assert __debug__
    for name in sys.argv[2:]:
        if name == "--check":
            continue
        net, mode, grid_um = name.split(":")
        assert mode in ("nominal", "thin") and grid_um in ("80", "160")
        run(Path(sys.argv[1]), net, mode=="thin", int(grid_um)/1000, "--check" in sys.argv)
        gc.collect()
