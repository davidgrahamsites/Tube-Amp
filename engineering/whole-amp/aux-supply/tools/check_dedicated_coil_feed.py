"""Compare the three relay loads with two enclosed AC/DC module ratings at 70 C."""
import json
from pathlib import Path

RESULT = Path(__file__).resolve().parents[1] / "results" / "dedicated-coil-feed.json"
COILS_OHM = [150, 150, 500]
# The manufacturer specifies the voltage temperature coefficient only through 50 C.
# Reserve an additional +/-2% across the full trial range pending verification.
HIGH_V = 12 * (1 + .025 + .02) + .2
LOW_V = 12 * (1 - .025 - .02) - .2
COPPER_PER_K = .00393


def screen():
    cold_factor = .9 * (1 + COPPER_PER_K * (0 - 25))
    peak_A = sum(HIGH_V / (coil * cold_factor) for coil in COILS_OHM)
    rows = []
    for model, rated_A in (("IRM-05-12", .42), ("IRM-10-12", .85)):
        # Both page 3 horizontal derating graphs give about 50% at 70 C.
        # Also impose a separate 20% low-line allowance at 108 V.
        usable_A = rated_A * .50 * .80
        usable_W = 12 * usable_A
        rows.append(dict(model=model, usable_A=usable_A, usable_W=usable_W,
                         margin_A=usable_A-peak_A, margin_W=usable_W-HIGH_V*peak_A))
    pickup = {name: LOW_V - .3 - room_V * (1 + COPPER_PER_K * (85 - 25))
              for name, room_V in (("Pickering", 9), ("Littelfuse", 8))}
    return dict(checkpoint="CB-278", loads_ohm=COILS_OHM, high_V=HIGH_V, low_V=LOW_V,
                module_ambient_C=70, coil_resistance_tolerance=.10, coil_cold_C=0,
                peak_A=peak_A, peak_W=peak_A*HIGH_V, nominal_A=sum(12/r for r in COILS_OHM),
                candidates=rows, pickup_margin_at_85C_V=pickup, driver_and_harness_drop_V=.30,
                pickup_model="Constant pickup ampere-turns relative to 25 C. Verify on hot parts.",
                sources=["https://www.meanwell.com/Upload/PDF/IRM-05/IRM-05-SPEC.PDF",
                         "https://www.meanwell.com/Upload/PDF/IRM-10/IRM-10-SPEC.PDF",
                         "https://www.pickeringrelay.com/pdfs/67-68-high-voltage-reed-relays.pdf",
                         "https://www.littelfuse.com/assetdocs/littelfuse_reed_relays_he700_datasheet.pdf?assetguid=5d4d8689-206e-482c-a2f9-47d233a978eb"],
                hardware_verified=False)


if __name__ == "__main__":
    RESULT.write_text(json.dumps(screen(), indent=2) + "\n")
