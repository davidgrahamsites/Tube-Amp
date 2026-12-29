"""Export T05 temperature maxima and signed through-stack heat in 0.5 mm bins."""
from base64 import b64encode
from pathlib import Path
from hashlib import sha256
import json
import sys
import zlib
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def encode(temp, flow, result):
    assert temp.shape == (4, 256, 432) and flow.shape == (3, 256, 432)
    assert abs(float(np.nanmax(temp)) - result["max_C"]) < .00001
    np.testing.assert_allclose(np.nansum(flow, axis=(1, 2), dtype=float),
                               [v["net_W"] for v in result["through"]], atol=1.e-6)
    # A missing cell is a hole. Count only present cells in each block.
    inside = np.isfinite(temp)
    assert np.array_equal(np.isfinite(flow), inside[1:] & inside[:-1])
    hot = np.max(np.where(inside, temp, -np.inf).reshape(4, 128, 2, 216, 2), axis=(2, 4))
    transfer = np.nansum(flow.reshape(3, 128, 2, 216, 2), axis=(2, 4), dtype=float)
    mask = np.isfinite(flow).reshape(3, 128, 2, 216, 2).any(axis=(2, 4))
    v = np.concatenate([hot * 100., np.where(mask, transfer * 1.e6, -np.inf)])
    finite = np.isfinite(v)
    assert abs(v[finite]).max() < 32767.
    packed = np.where(finite, np.rint(v), -32768).astype("<i2")
    assert np.max(np.abs(v[finite] - packed[finite])) <= .50001
    # The exact plane sums come from the original network. Display bins are rounded individually.
    raw = packed.tobytes()
    blob = zlib.compress(raw, level=6)
    assert zlib.decompress(blob) == raw
    return b64encode(blob).decode("ascii")


def pad_reader(grid, contacts):
    # Map the solver node numbers back into the retained temperature cube.
    index = grid.index.ravel()
    ok = index >= 0
    inverse = np.empty(ok.sum(), dtype=np.int64)
    inverse[index[ok]] = np.flatnonzero(ok)
    assert np.array_equal(index[inverse], np.arange(len(inverse)))
    return {k: (inverse[ids], weights) for k, (ids, weights) in contacts.items()}


def pads_for_a(folder, thin):
    sys.path.insert(0, str(ROOT/"thermal"))
    import material as mat
    import plate
    spec = mat.load(folder, thin, .25)
    grid = mat.solid.Grid.create("T05", spec, 0)
    board, _, _ = mat.c.build(thin)
    pads = pad_reader(grid, plate.terminals(board, grid))
    assert len(pads) == 55
    return pads


def measured_pads(rec, pads, temp, watts):
    mapping = {}
    flat = temp.ravel()
    for ref, (ids, weights) in pads.items():
        values = flat[ids].astype(float)
        assert np.isfinite(values).all()
        peak = float(values.max())
        if ref in rec["terminals"]:
            expected = rec["terminals"][ref]
            assert abs(peak - expected["peak_C"]) < .00001
            assert abs(float(values @ weights) - expected["mean_C"]) < .00001
        mapping[ref] = [round(watts["parts_W"][ref]*1.e3, 5), round(peak, 4)]
    assert not any(power for k, power in watts["parts_W"].items() if k not in mapping)
    return mapping


def case(cache, key, rec, watts, pads):
    assert abs(rec["total_W"] - watts["total_board_W"]) < 1.e-8
    assert abs(rec["total_W"] - sum(rec["faces_W"].values())) < 1.e-7
    assert abs(sum(watts["parts_W"].values()) + watts["copper_W"] - rec["total_W"]) < 1.e-8
    assert all(abs(r["net_W"] - r["down_W"] + r["up_W"]) < 1.e-7 for r in rec["through"])
    temp = cache[key+"_temp"]
    part = measured_pads(rec, pads, temp, watts)
    return dict(code=watts["code"], carrier=watts["frequency_khz"], feed=watts["feed"],
                stress=watts["stress"], peak=rec["max_C"], floor=rec["minimum_C"],
                xy=rec["peak_local_mm"], index=rec["layer"], watts=rec["total_W"],
                copper=watts["copper_W"], front=rec["faces_W"]["front"],
                back=rec["faces_W"]["back"], through=rec["through"], parts=part,
                grid=encode(temp, cache[key+"_flow"], rec))


def bundle(evidence, cache, board, label, targets, pads):
    loads = read(evidence / "board-loads.json")
    assert not loads["release"] and not loads["hardware_verified"]
    result = dict(board=sha(board), revision=label, pitch_mm=.5, groups={}, hardware_verified=False,
                  release=False, loads=sha(evidence / "board-loads.json"), code=sha(Path(__file__)))
    count = 0
    for target in targets:
        doc = read(evidence/(target+".json"))
        assert doc["geometry"][board.name] == result["board"] and doc["step_mm"] == .25
        assert not doc["release"] and not doc["hardware_verified"]
        cases = {}
        prefix = doc["mode"] + "-"
        with np.load(cache/(target+".npz"), allow_pickle=False) as stream:
            for key, value in doc["results"].items():
                assert key.startswith(prefix)
                cases[key[len(prefix):]] = case(stream, key, value, loads["results"][key], pads[doc["mode"]])
                count += 1
        hot = doc["hottest"][len(prefix):]
        assert cases[hot]["peak"] == max(r["peak"] for r in cases.values())
        result["groups"][prefix+doc["environment"]] = dict(air=doc["air_C"], h=doc["h_W_m2K"],
            stamp=sha(evidence/(target+".json")), file=target, hot=hot, cases=cases)
    return result, count


def write(out, data, check):
    text = "window.T05_HEAT="+json.dumps(data, separators=(",", ":"), allow_nan=False)+";\n"
    if check:
        assert text == out.read_text()
    else:
        out.write_text(text)
    print("heat_fields.py", len(text), "bytes", sha(out)[:16], flush=True)


def main():
    names = [f"tray-{m}-0.25-{e}" for m in ("nominal", "thin") for e in ("open", "restricted")]
    doc, count = bundle(EVIDENCE, Path(sys.argv[1])/"carrier-thermal", ROOT/"board/T05_Return.kicad_pcb",
                        "T05-A", names, {k: pads_for_a(Path(sys.argv[1]), k == "thin") for k in ("thin", "nominal")})
    assert count == 52 and doc["board"] == read(EVIDENCE/"native.json")["board_sha256"]
    write(EVIDENCE/"heat-fields.js", doc, "--check" in sys.argv)


if __name__ == "__main__":
    assert __debug__
    main()
