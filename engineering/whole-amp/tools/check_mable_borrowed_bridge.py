"""Set a borrowed TI bridge board to the Renegade's normal pedal input level."""
import argparse
import json
from math import log10, sqrt

from check_loaded_return_mix import change
from check_mable_filter_trial import SIM, low_level_gain, trial_decks
from check_return_bridge_gain_trim import FEEDBACK, playing, set_gain
from check_return_upper_band import simulate
from return_pedal_reference import fixture_hash
from screen_return_filter_parts import model_paths


def stock_board(deck):
    # C22 couples the grounded source return to the negative chip input.
    # It contributes no audio excitation in this differential AC equivalent.
    deck = change(deck, "Ceqchip eq2_out signal 1.5u",
                  "Rseries eq2_out j9 1k\nRshunt j9 eqmid 1k\nCevm19 j9 signal 1u")
    deck = change(deck, "Reqchip signal 0 60k", "Reqchip signal 0 30k")
    for side in ("p", "n"):
        # Keep chip conduction resistance and choke DCR on their correct
        # sides of the pre-choke snubber. Use Murata's typical 19 mΩ DCR.
        src, sw, leg, out = (n + side for n in ("src", "sw", "leg", "f"))
        deck = change(deck, f"Rbridge{side} {src} {leg} 0.1595", "\n".join([
            f"Rbridge{side} {src} {sw} 0.09", f"Rchoke{side} {sw} {leg} 0.019",
            f"Csnub{side} {sw} snub{side} 330p", f"Rsnub{side} snub{side} 0 10",
            f"Cdamp{side} {out} damp{side} 10n", f"Rdamp{side} damp{side} 0 3.3",
        ]))
    return deck


def run(files):
    basis = json.loads((SIM / "mable-filter-trial.json").read_text())
    reference = basis["rows"]["one_stage"]
    target = basis["low_level_target_Vrms"]
    start = 4990 + reference["trimmer_ohm"]
    base = trial_decks(model_paths(files), basis["winding"])["one_stage"]
    stock = stock_board(base)
    before = low_level_gain(set_gain(stock, start, 26)) * 0.1 / sqrt(2)
    needed_gain = (1 + FEEDBACK / start) * target / before
    ground_leg = FEEDBACK / (needed_gain - 1)
    deck = set_gain(stock, ground_leg, 26)
    low = low_level_gain(deck) * 0.1 / sqrt(2)
    if abs(low - target) > 0.001 or not 4990 <= ground_leg <= 9990:
        raise ValueError("The existing trimmer did not reach the low-level target.")
    probes = [(1, hz, hz) for hz in (43.65, 82.41, 1000, 5000, 10000, 20000)]
    custom = simulate((set_gain(base, start, 20), probes))
    borrowed = simulate((deck, probes))
    high = playing(deck, 1.35)
    limits = reference["strong_1p35Vpk"][0]["reference_window_Vpk"]
    level = high["fundamentals_Vpk"]["fx_return"]
    return dict(checkpoint="CB-496", hardware_verified=False,
                source="mable-filter-trial.json", circuit_details="../../component-selection/current-build/return-evm-interface.json",
                choke_source="https://www.murata.com/~/media/webrenewal/products/inductor/chip/tokoproducts/wirewoundferritetypeforpl/m_ds126c2.ashx",
                scope="Nominal warmed-up average bridge, active spring, Mable winding assumptions carried over from CB-495. RDS = 90 mΩ per leg; Murata choke copper = 19 mΩ typical per leg. Nominal stock input capacitor and input resistance. Omits PWM, startup, semiconductor limiting, core nonlinearities, winding capacitance, and installed behavior.",
                wiring="Filter pin 1 via 1 kΩ to J9 centre; J9 centre via 1 kΩ to the buffered midpoint at pin 7. J9 shell to signal ground.",
                target_JR1_Vrms=target, starting_JR1_Vrms=before, stock_trim_ohm=ground_leg-4990,
                adjusted_JR1_Vrms=low, strong_JR1_window_Vpk=limits, strong_inside_window=limits[0] <= level <= limits[1],
                stock_minus_custom_dB={str(hz): 20*log10(abs(borrowed[hz]/custom[hz])) for hz in custom},
                strong_1kHz=high, deck_sha256=fixture_hash(deck))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs=3, metavar="FILE", help="SiC, diode and TLV9152 models in project order")
    result = run(parser.parse_args().models)
    (SIM / "mable-borrowed-bridge.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
