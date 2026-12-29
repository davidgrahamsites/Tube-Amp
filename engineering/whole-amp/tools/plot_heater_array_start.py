"""Draw the two measured model quantities used in the CB-499 startup decision."""
import json
from pathlib import Path

import matplotlib.pyplot as plt

sim = Path(__file__).resolve().parents[1] / "simulation"
rows = json.loads((sim / "heater-array-start.json").read_text())["runs"]
figure, (timing, monitor) = plt.subplots(1, 2, figsize=(8, 3.1), layout="constrained")
positions = [1, 0]
for offset, key, label, color in ((0.16, "CB482", "39 kΩ pair", "#687781"),
                                   (-0.16, "CB499", "24 resistors", "#156c67")):
    durations = [r[key]["time_to_95pct_after_request_s"] for r in rows]
    bars = timing.barh([y + offset for y in positions], durations, 0.25, label=label, color=color)
    timing.bar_label(bars, fmt="%.3f s", padding=3, fontsize=8)
timing.set(xlim=(0, 2.15), xlabel="Seconds after the start command", title="Preamp reaches 95% of 267.11 V")
timing.legend(loc="lower center", ncols=2, bbox_to_anchor=(0.5, -0.49), fontsize=8, frameon=False)
peak = [1000 * r["CB499"]["highest_fast_monitor_A"] for r in rows]
bars = monitor.barh(positions, peak, height=.4, color="#156c67")
monitor.bar_label(bars, fmt="%.1f mA", padding=3, fontsize=8)
monitor.axvline(450, linestyle="--", color="#9d492d", linewidth=1.6)
monitor.text(447, .5, "450 mA trip", ha="right", va="center", color="#803819", fontsize=8)
monitor.set(xlim=(0, 495), xlabel="Peak monitor reading (mA)", title="Transformer winding monitor")
for axis in (timing, monitor):
    axis.set_yticks(positions, [f'{r["mains_V"]} V' for r in rows])
    axis.set_ylim(-.40, 1.40)
    axis.spines[["right", "top"]].set_visible(False)
    axis.set_axisbelow(True)
    axis.xaxis.grid(True, alpha=.18)
plt.rcParams["svg.hashsalt"] = "renegade-heater-array-start"
figure.savefig(sim / "heater-array-start.svg", metadata={"Date": None})
