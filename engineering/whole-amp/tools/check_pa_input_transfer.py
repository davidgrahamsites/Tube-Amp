"""Test disconnection of charged PA input branches at the existing mute command."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import partial
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from unittest.mock import patch

from check_pa_reserve_window import SIM, original_circuit, reserve_circuit, tracking


def transfer_circuit(deck, mode, models, gain, *, variant):
    change = tracking.pa.replace_line
    if mode == "reserve":
        deck = reserve_circuit(deck,mode,models,gain,source_magnitude=4.3,bleed=680000*1.02)
        lower = "local_neg"
    else:
        assert mode == "grounded" and variant == "transfer"
        deck = original_circuit(deck,mode,models,gain)
        deck = change(deck,"CIN2 cjoin plus 1u","CIN2 cjoin input_plate 1u\nRinput_pad input_plate plus 2.2k")
        deck = change(deck,"RBLEED port 0 1meg",f"RBLEED port 0 {680000*1.02}")
        lower = "0"
    if variant == "control":
        return deck
    # Keep rail and differential diodes on the actual IC pins. Disconnect the
    # charged input, feedback, and upstream tracking network on the signal side.
    branches = {"plus":["Rinput_pad","RB3","RB2"],"minus":["RF2","RG","RGDC"]}
    if mode == "reserve":
        branches["plus"].append("DpinP")
        branches["minus"].append("DpinN")
    for pin, parts in branches.items():
        for part in parts:
            old, = [line for line in deck.splitlines() if line.startswith(part+" ")]
            tokens = old.split()
            assert tokens.count(pin)==1
            tokens[tokens.index(pin)] = "branch_"+pin
            deck = change(deck,old," ".join(tokens))
    additions = [".model PA_PLAY SW(Ron=10 Roff=1e9 Vt=10 Vh=0.05)",
                 ".model PA_MUTE SW(Ron=10 Roff=1e9 Vt=-8 Vh=0.05)",
                 "Rtransfer_top chiprail8 mute_ref 450k",f"Rtransfer_bottom mute_ref {lower} 50k",
                 "Ctransfer_top chiprail8 mute_ref 10p",f"Ctransfer_bottom mute_ref {lower} 90p"]
    for pin in branches:
        if variant in ("disconnect", "transfer"):
            additions += [f"Splay_{pin} branch_{pin} {pin} island13 cmd13 PA_PLAY",
                          f"Cplay_off_{pin} branch_{pin} {pin} 10p"]
        else:
            additions.append(f"Vplay_tie_{pin} branch_{pin} {pin} 0")
        if variant in ("shunt", "transfer"):
            additions += [f"Smute_{pin} {pin} mute_ref cmd13 island13 PA_MUTE",
                          f"Cmute_off_{pin} {pin} mute_ref 10p"]
    return change(deck,".end","\n".join(additions)+"\n.end")


def test(job):
    models, mode, variant, site = job
    candidate = partial(transfer_circuit,variant=variant)
    observe = ("cap_internal",) if variant=="control" else ("cap_internal","branch_plus","branch_minus","mute_ref")
    with patch.object(tracking,"circuit",candidate):
        row = tracking.fault((models,mode,site,8,1,130,"at_fault",8,4),
                             mute_delay_us=1.369,input_observations=observe)
    row["variant"] = variant
    row["pin_limits_met"] = row["raw_upper_excess_V"]<=0 and row["raw_lower_margin_V"]>=0
    row["quiet_receiver"] = row["receiver_change_V"]<=.700
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sic","us1g","bav","pnp"):
        parser.add_argument(name,type=Path)
    models = tuple(vars(parser.parse_args()).values())
    source = SIM/"pa-reserve-window.json"
    reference = json.loads(source.read_text())
    jobs = [(models,"reserve",variant,site) for variant,site in
            product(("control","disconnect","shunt","transfer"),("pin","pin_both","pin_to_reserve"))]
    jobs += [(models,"grounded","transfer",site) for site in ("pin","pin_both")]
    target = SIM/"pa-input-transfer.json"
    record = dict(checkpoint="CB-376",hardware_verified=False,layout_adopted=False,
                  scope="Switch feasibility limits. The assumed contacts have 10 Ω on, 1 GΩ off and 10 pF parallel "
                        "capacitance. Response is imposed by the existing mute command; specific devices, charge "
                        "injection, isolation, driver operation and healthy audio remain unqualified.",
                  source_sha256={source.name:sha256(source.read_bytes()).hexdigest()},
                  case_count=len(jobs),complete=False,rows=[])
    with ProcessPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(test,job) for job in jobs]
        for future in as_completed(futures):
            row=future.result()
            if row["variant"]=="control":
                prior, = [r for r in reference["rows"] if r["source_magnitude_V"]==4.3 and r["resistor_corner"]==1
                          and r["stop_ms"]==8 and r["fault"]==row["fault"]]
                assert row["deck_sha256"]==prior["deck_sha256"]
                assert abs(row["raw_upper_excess_V"]-prior["max_pin_upper_excess_V"])<.0001
            record["rows"].append(row)
            record["rows"].sort(key=lambda r:(r["circuit"],r["variant"],r["fault"]))
            record["complete"]=len(record["rows"])==len(jobs)
            tmp=target.with_suffix(".partial")
            tmp.write_text(json.dumps(record,indent=2,allow_nan=False)+"\n")
            tmp.replace(target)


if __name__=="__main__":
    main()
