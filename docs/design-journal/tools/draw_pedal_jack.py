"""Illustrate the switched jack and the paired CB-427 peak measurements."""

from pathlib import Path
import json

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
import pymupdf
from journal_cad_art import schematic_png

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / "docs/design-journal/figures"


def main():
    source = (
        ROOT / "engineering/whole-amp/three-board-layout/review/main-effects-loop.pdf"
    )
    with pymupdf.open(source) as doc:
        crop = pymupdf.Rect(750, 490, 946, 558)
        words = doc[0].get_textbox(crop)
        if not all(net in words for net in ("J4", "PEDAL_RETURN", "PEDAL_NORMAL")):
            raise ValueError(
                "Expected jack and net labels outside the selected drawing"
            )
        schematic_png(doc[0], crop, OUTPUT / "j4-return-contact.png", 784, 272)
    data = json.loads(
        (ROOT / "engineering/whole-amp/simulation/return-live-jack.json").read_text()
    )
    rows = {(r["direction"], r["phase"]): r for r in data["checks"]}
    phases = ["rising_zero", "positive_crest", "falling_zero", "negative_crest"]
    labels = ["Rising zero", "Positive crest", "Falling zero", "Negative crest"]
    plt.rcParams.update(
        {
            "svg.fonttype": "none",
            "svg.hashsalt": "renegade-journal-cb427",
            "font.size": 10,
        }
    )
    fig, axes = plt.subplots(
        1, 2, figsize=(8.8, 3.55), sharex=True, sharey=True, layout="constrained"
    )
    for ax, direction in zip(axes, ("insert", "remove"), strict=True):
        for i, phase in enumerate(phases):
            item = rows[direction, phase]
            v, w = item["live_speaker_peak_V"], item["continuous_peak_V"]
            ax.plot([v, w], [i, i], color="#acb8ba", lw=2, zorder=1)
            ax.scatter(
                v,
                i,
                color="#076b69",
                s=42,
                zorder=3,
                label="Plug moved" if i == 0 else None,
            )
            ax.scatter(
                w,
                i,
                color="#ab4c27",
                marker="D",
                s=32,
                zorder=3,
                label="Kept playing" if i == 0 else None,
            )
            ax.annotate(
                f"{v:.2f}",
                (v, i),
                xytext=(-4, -14),
                textcoords="offset points",
                fontsize=8,
                ha="right",
            )
        ax.set(
            title="Insert the plug" if direction == "insert" else "Remove the plug",
            yticks=range(4),
            yticklabels=labels,
            xlim=(12, 25),
            ylim=(3.48, -0.4),
            xlabel="Peak voltage across 8 Ω (V)",
        )
        ax.grid(axis="x", alpha=0.2)
        ax.spines[["top", "right", "left"]].set_visible(False)
    fig.legend(
        *axes[0].get_legend_handles_labels(),
        loc="outside lower center",
        ncol=2,
        frameon=False,
    )
    fig.savefig(OUTPUT / "j4-live-peaks.svg", metadata={"Date": None})
    plt.close(fig)


if __name__ == "__main__":
    main()
