"""Compare the Eminence Ragin Cajun free-air bass load with the CB-364 8 ohm reference."""
import argparse
from hashlib import sha256
import json
from math import log10, pi
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_loaded_return_mix import change
from check_output_load_response import downstream
from check_speaker_resonance_load import SIM, SP, baseline, replay_winding, set_magnetics, terminal_load

DATASHEET = "https://eminence.com/products/ragin_cajun"
FREQUENCIES = (82.4, 84.0, 94.0, 110.0)
RE, LE, FS, QMS, QES = 7.01, 0.00038, 84.0, 11.42, 0.54
RM = RE * QMS / QES
LM = RM / (2 * pi * FS * QMS)
CM = QMS / (2 * pi * FS * RM)


def response(deck, candidate):
    if candidate:
        network = "\n".join((
            f"Rvoice voice coil {RE}", f"Lvoice coil motion {LE}",
            f"Rmotion motion 0 {RM:.15g}", f"Lmotion motion 0 {LM:.15g}",
            f"Cmotion motion 0 {CM:.15g}",
        ))
        deck = change(deck, "Rtest voice 0 8", network)
    SP.load(deck)
    SP.cmd("op")
    rows = {}
    for hz in FREQUENCIES:
        SP.cmd(f"ac lin 1 {hz} {hz}")
        assert abs(complex(SP.vector("frequency")[-1]).real - hz) < 1e-6
        voltage = complex(SP.vector("v(speaker)")[-1])
        current = complex(SP.vector("i(vload_sense)")[-1])
        measured = voltage / current
        jw = 2j * pi * hz
        expected = RE + jw * LE + 1 / (1 / RM + 1 / (jw * LM) + jw * CM) if candidate else 8.0
        assert abs(measured - expected) < 1e-6
        power = 0.5 * (voltage * current.conjugate()).real
        assert abs(power - 0.5 * abs(current)**2 * expected.real) < 1e-8
        rows[hz] = dict(impedance_ohm=[measured.real, measured.imag], voltage_Vpk=abs(voltage),
                        current_Apk=abs(current), real_W=power)
    SP.cmd("destroy all")
    SP.cmd("remcirc")
    return sha256(deck.encode()).hexdigest(), rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sic", "us1g", "bav", "us1m"):
        parser.add_argument(name)
    models = tuple(vars(parser.parse_args()).values())
    paths = [SIM / name for name in ("speaker-resonance-small-signal.json", "output-tap-interface.json",
                                      "preamp-winding-restart.json")]
    reference, interface, restart = (json.loads(path.read_text()) for path in paths)
    control, = [r for r in reference["rows"] if r["load"] == "resistor" and r["winding"] == "response_fit"]
    original, = [r for r in restart["rows"] if r["mains_V"] == 198 and r["params"]["preload_ohm"] == 96900]
    fit = interface["response_based_small_signal_screen"]
    windings = fit["magnetizing_H"], fit["leakage_H"]
    assert all(reference["source_sha256"][p.name] == sha256(p.read_bytes()).hexdigest() for p in paths[1:])

    def compare(base, end, *_):
        deck = set_magnetics(terminal_load(downstream(base, reference["held_idle_rails_V"]), "resistor"), windings)
        resistor_hash, resistor = response(deck, False)
        assert resistor_hash == control["deck_sha256"]
        common = [p for p in control["points"] if p["hz"] in FREQUENCIES]
        assert len(common) == 3
        for p in common:
            assert abs(resistor[p["hz"]]["voltage_Vpk"] - p["speaker_V_per_V"]) < 1e-7
        speaker_hash, speaker = response(deck, True)
        rows = [dict(Hz=hz, resistor=resistor[hz], speaker=speaker[hz],
                     voltage_change_dB=20 * log10(speaker[hz]["voltage_Vpk"] / resistor[hz]["voltage_Vpk"]),
                     real_power_ratio=speaker[hz]["real_W"] / resistor[hz]["real_W"]) for hz in FREQUENCIES]
        return dict(resistor_deck_sha256=resistor_hash, speaker_deck_sha256=speaker_hash, rows=rows)

    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp) / "main.xml")
        subprocess.run([baseline.amp.loop.CLI, "sch", "export", "netlist", "--format", "kicadxml",
                        "-o", xml, str(baseline.amp.BOARD)], check=True)
        result = replay_winding(original, "drawing_copper", models, xml, compare)["trace"]
    record = dict(checkpoint="CB-389", hardware_verified=False, source=DATASHEET,
                  source_sha256={p.name: sha256(p.read_bytes()).hexdigest() for p in paths},
                  speaker_parameters=dict(Re_ohm=RE, Le_H=LE, Fs_Hz=FS, Qms=QMS, Qes=QES,
                                          motional_R_ohm=RM, motional_L_H=LM, motional_C_F=CM),
                  scope="Small-signal response per 1 V peak dry input at JR1, CB-364 held warm 198 V mains "
                        "operating point, original feedback and matched 8 ohm tap. Nominal free-air parameters. "
                        "Installed cabinet loading, cone excursion, limiting, heat and acoustic output remain open.",
                  **result)
    path = SIM / "ragin-cajun-bass-load.json"
    path.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    for row in result["rows"]:
        print(row["Hz"], row["speaker"]["impedance_ohm"], row["voltage_change_dB"], row["real_power_ratio"])


if __name__ == "__main__":
    main()
