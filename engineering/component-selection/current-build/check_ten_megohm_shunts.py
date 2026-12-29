"""CB-474. Test both audio shunts in the full no-pedal circuit at their working resistance limits."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
AMP = HERE.parents[1] / "whole-amp"
sys.path.insert(0, str(AMP / "tools"))
import check_normalled_return_gain as loop


def response(deck, nodes):
    loop.sp.load(deck)
    try:
        loop.sp.cmd("save " + " ".join(f"v({n})" for n in nodes))
        loop.sp.cmd("op")
        offsets = {n: float(loop.sp.vector("v(" + n + ")")[0]) for n in nodes}
        loop.sp.cmd("ac dec 48 20 20000")
        hz = np.asarray(loop.sp.vector("frequency")).real
        np.testing.assert_allclose(hz, np.geomspace(20, 20000, 145), rtol=1e-7)
        values = np.array([loop.sp.vector("v(" + n + ")") for n in nodes])
        if not np.isfinite(values).all() or np.any(np.abs(values) < 1e-15):
            raise ValueError("Unresolved small-signal response")
        return hz, values, offsets
    finally:
        loop.sp.cmd("destroy all")
        loop.sp.cmd("remcirc")


def run(models):
    original = json.loads((loop.SIM / "normalled-return-gain.json").read_text())
    part = json.loads((HERE / "ten-megohm-shunts.json").read_text())
    low, high = part["rating"]["screen_resistance_ohm"]
    result = {}
    with TemporaryDirectory() as directory:
        xml = Path(directory) / "main.xml"
        subprocess.run([loop.loop.CLI, "sch", "export", "netlist", "--format", "kicadxml",
                        "-o", str(xml), str(loop.BOARD)], check=True, capture_output=True)
        for channel in ("clean", "dirty"):
            deck = loop.coupled(models, xml, channel, False, original["settings"]["bridge_21dB"], 1)
            source, = [r for r in original["runs"] if r["channel"] == channel and r["volume_fraction"] == 1
                       and not r["J3_monitor"] and r["return_design"] == "bridge_21dB"]
            assert loop.fixture_hash(deck) == source["deck_sha256"]
            deck = loop.change(deck, "R616 OUT_BUF OUT_AC 100.0", "R616 OUT_BUF OUT_AC 560")
            assert "VSOURCE PICKUP 0 DC 0 AC 1 SIN(0 0.1 1000)" in deck
            # Retain only the pickup as an independent AC source in this preamp test.
            for line in deck.splitlines():
                tokens = line.upper().split()
                if tokens and tokens[0].startswith(("V","I")) and tokens[0] != "VSOURCE" and "AC" in tokens:
                    assert float(tokens[tokens.index("AC") + 1]) == 0, line
            nodes = (("clean_out",) if channel == "clean" else ()) + ("external_send", "mix_out", "speaker")
            hz, nominal, offsets = response(deck, nodes)
            rows = []
            speaker_changes = {0: [], 1: []}
            for r24, r43, cap_pf in product((low, high), (low, high), (0, 1)):
                trial = loop.change(deck, "R24 MIX_OUT 0 10000000.0", f"R24 MIX_OUT 0 {r24:.10g}")
                trial = loop.change(trial, "Rloop_43 clean_out 0 10meg", f"Rloop_43 clean_out 0 {r43:.10g}")
                if cap_pf:
                    trial = loop.change(trial, ".end", "Ctrial24 MIX_OUT 0 1p\nCtrial43 clean_out 0 1p\n.end")
                _, readings, _ = response(trial, nodes)
                delta = 20 * np.log10(np.abs(readings / nominal))
                speaker_changes[cap_pf].append(delta[nodes.index("speaker")])
                extrema = {}
                for name, diff in zip(nodes, delta):
                    idx = int(np.argmax(np.abs(diff)))
                    extrema[name] = dict(largest_abs_change_dB=float(abs(diff[idx])),
                                         signed_change_dB=float(diff[idx]), frequency_Hz=float(hz[idx]))
                rows.append(dict(R24_ohm=r24, R43_ohm=r43, assumed_added_pF_per_part=cap_pf,
                                 deck_sha256=loop.fixture_hash(trial), extrema=extrema))
            result[channel] = dict(baseline_CB458_sha256=source["deck_sha256"], corrected_nominal_sha256=loop.fixture_hash(deck),
                                   nominal_DC_V=offsets, trials=rows,
                                   speaker_envelopes_dB={str(pf): {
                                       "min": np.min(curves, axis=0).tolist(), "max": np.max(curves, axis=0).tolist()}
                                       for pf, curves in speaker_changes.items()})
    return dict(checkpoint="CB-474", hardware_verified=False, frequency_Hz=[20,20000], points=145, measured_frequencies_Hz=hz.tolist(),
                stimulus="AC 1 V at the pickup for linearized response; full volume, empty SEND and RETURN, 8 ohm load, fixed supplies, 85 C. CB458 panel reverb circuit with corrected 560 ohm R616.",
                model_sha256={Path(m).name:sha256(Path(m).read_bytes()).hexdigest() for m in models},
                scope="Operating resistance limits are a sensitivity test. One extra pF per shunt is a separate parasitic trial. Actual capacitance, leakage and noise await installed checks.",
                channels=result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs=3, help="Same SiC, US1G and TLV9152 model files used for CB-458.")
    report = run(parser.parse_args().models)
    (HERE / "ten-megohm-response.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "renegade-cb474"})
    fig, axes = plt.subplots(1, 2, figsize=(8.8, 3.7), layout="constrained", sharey=True)
    for ax, (channel, data) in zip(axes, report["channels"].items()):
        for key, color, label in (("1", "#4887bb", "Resistance limits plus 1 pF"),
                                  ("0", "#cd6c2d", "Resistance limits only")):
            band = data["speaker_envelopes_dB"][key]
            ax.fill_between(report["measured_frequencies_Hz"], band["min"], band["max"],
                            color=color, alpha=.34)
            ax.semilogx(report["measured_frequencies_Hz"], band["min"], color=color, label=label)
            ax.semilogx(report["measured_frequencies_Hz"], band["max"], color=color)
        ax.set_title("Clean channel" if channel == "clean" else "Drive channel")
        ax.set_xlabel("Pickup signal frequency (Hz)")
        ax.axhline(0, lw=.6, color="black")
        ax.grid(alpha=.18)
    axes[0].set_ylabel("Change at speaker terminals (dB)")
    axes[0].legend(loc="lower left", fontsize=8)
    fig.savefig(HERE / "ten-megohm-response.svg", metadata={"Date": None})
    plt.close(fig)
    print("Two nominal circuits and 16 full-circuit resistance and capacitance trials completed.")
