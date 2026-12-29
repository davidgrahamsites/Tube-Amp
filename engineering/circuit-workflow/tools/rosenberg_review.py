"""Recheck two return paths, the U6 reserve and the two noise examples."""
import argparse
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = HERE.parents[3]
LAYOUT = ROOT / "engineering/whole-amp/revision-b-layout"
OUT = HERE.parents[1] / "evidence/rosenberg-review.json"
LOAD = LAYOUT / "installed-view/evidence/mated-loads.json"
PATHS = [LAYOUT / d / "evidence/ground.json" for d in ("film-heat", "direct-return")]
DELIVERY = LAYOUT / "series-load/evidence/delivery.json"
STAGE = LAYOUT / "evidence/loss-clean-220-64.json"


def ground():
    saved = json.loads(LOAD.read_bytes())["records"]["power"]["GND"]["cases"]["102-drive-64"]
    current = saved["A"]
    assert saved["flow"] == {"anchor":"J1107.1","sinks_A":{"C29.2":current}}
    rows = []
    for path in PATHS:
        result = json.loads(path.read_bytes())
        r = result["group"]
        assert not result["hardware_verified"] and not r["warnings"]
        assert (r["source"], r["sink"], r["grid_mm"], r["calculation_A"]) == ("J1107.1", "C29.2", .075, .01)
        assert math.isclose(r["watts"], .01**2 * r["mohm"] / 1000, rel_tol=1e-6)
        rows.append(dict(pcb=result["pcb_hash"], milliohm=r["mohm"], loss_mW=current**2*r["mohm"]))
    return dict(source="102-drive-64, same RMS current on both drawings", current_A=current, paths=rows,
                scope="Single path only. No measured hum or bias transfer.")


def supply():
    data = json.loads(DELIVERY.read_bytes())
    rows = []
    for load in (39, 41):
        r, = (row for row in data["rows"] if row["index"] == 61 and row["extra_mA"] == load)
        v = r["bank_floor_V"] - sum(r["positive_drops_V"].values())
        assert math.isclose(v, r["input_V"], abs_tol=1e-10)
        reserve = (v - 16) * 1000
        extra = reserve / r["positive_A"]
        assert math.isclose(extra, 1000*r["fuse_change_at_floor_ohm"], abs_tol=1e-8)
        rows.append(dict(extra_mA=load, floor_V=r["bank_floor_V"], loss_V=r["positive_total_V"],
                         input_V=v, positive_A=r["positive_A"], reserve_mV=reserve,
                         positive_only_margin_mohm=extra, meets_16V=(reserve>=0)))
    assert [r["meets_16V"] for r in rows] == [True,False]
    return dict(case="Row 61, 198 V. Fixed current and common impedance for each positive-only comparison.", rows=rows)


def resistor():
    r = json.loads(STAGE.read_bytes())["windows"][0]["cards"]["R4"]
    resistance, v = float(r["value"]), abs(r["mean_V"])
    assert r["nodes"] == ["b_early","cl_p1"] and resistance == 100_000
    k, temp, lo, hi = 1.380649e-23, 298.15, 20, 20_000
    thermal = 1e6*math.sqrt(4*k*temp*resistance*(hi-lo))
    decades = math.log10(hi/lo)
    # The noise index is in dB relative to 1 microvolt per volt in one decade.
    example = v * math.pow(10, -30/20) * math.sqrt(decades)
    equal = 20*math.log10(thermal/(v*math.sqrt(decades)))
    assert math.isclose(v*10**(equal/20)*math.sqrt(decades), thermal)
    return dict(ohm=resistance, assumed_K=temp, band_Hz=[lo,hi], Vdc=v, thermal_uV=thermal,
                hypothetical_NI_dB=-30, example_excess_uV=example, equal_noise_index_dB=equal,
                scope="Open circuit, flat integration band. Assumed flicker noise only. Actual R4 noise index unknown.")


def calibration():
    # Use sample counts. There is no physical voltage calibration in this example.
    signal, noise = 20_000/math.sqrt(2), 1_000/math.sqrt(3)
    density = noise / math.sqrt(48_000/2)
    in_band = density*math.sqrt(10_100 - 100)
    assert math.isclose(in_band**2, noise**2 * 10000/24000)
    return dict(sample_rate_Hz=48000, band_Hz=[100,10100], signal_counts_RMS=signal,
                full_noise_counts_RMS=noise, noise_per_sqrt_Hz=density, band_noise_counts_RMS=in_band,
                full_dB=20*math.log10(signal/noise), band_dB=20*math.log10(signal/in_band),
                scope="Ideal uniform noise, one-sided white spectrum and in-band sine. No instrument connected.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    inputs = (HERE, LOAD, *PATHS, DELIVERY, STAGE)
    result = dict(source_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in inputs}, ground=ground(), supply=supply(), R4=resistor(),
                  calibration=calibration(), hardware_verified=False, release=False)
    if args.check:
        assert json.loads(OUT.read_text()) == result, "Review the source or numerical change before updating."
    else:
        OUT.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k!="source_sha256"}, indent=2))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Use Python without optimization to run all checks.")
    main()
