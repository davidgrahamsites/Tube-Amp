"""Fixed-current power accounting. No SPICE run and no change to a trim setting."""
from math import isclose


def close(value, expected):
    if not isclose(value, expected, rel_tol=2e-10, abs_tol=1e-11):
        raise ValueError((value, expected))


def cycles(record, switch_mohm):
    """Hold both simulated legs and the other powers fixed. Preserve signed stored energy."""
    out = []
    for c in record["cycles"]:
        pair = 0.
        for channel, terminal in (("P","positive"), ("N","negative")):
            square = c["rms_A"][terminal]**2
            close(c["losses_W"]["switch_"+channel], square * switch_mohm / 1000)
            close(c["losses_W"]["choke_"+channel], square * record["choke_ohm_each"])
            pair += square
        fixed = c["output_W"] - pair * (switch_mohm/1000 + record["choke_ohm_each"])
        other = (c["losses_W"]["low"] + c["losses_W"]["high"] + c["receiving_port_W"]
                 + sum(c["stored_W"].values()) + c["error_W"])
        close(fixed, other)
        assert abs(c["error_W"]) < 1e-5 and fixed > 0 and pair > 0
        out.append(dict(cycle=c["cycle"], fixed_W=fixed, sum_A2=pair, filter_A=c["filter_A"]))
    assert [r["cycle"] for r in out] == [17, 18]
    return out


def limit(rows, mode, allocation, increase_mA):
    """Solve each cycle inequality. Negative room means the other terms already exceed it."""
    rail = mode["rail_V"]
    baseline = mode["pvcc_A"] + mode["analog_and_protection_A"] + max(r["filter_A"] for r in rows)
    available = rail * (allocation + increase_mA/1000 - baseline) - mode["unmodeled_W"]
    cap = min((available - r["fixed_W"])*1000/r["sum_A2"] for r in rows)
    for item in rows:
        assert item["fixed_W"] + cap/1000 * item["sum_A2"] <= available + 1e-12
    close(max(r["fixed_W"] + cap/1000 * r["sum_A2"] for r in rows), available)
    return cap


def draw(rows, mode, leg_mohm):
    power = max(r["fixed_W"] + leg_mohm * r["sum_A2"]/1000 for r in rows)
    return (mode["pvcc_A"] + mode["analog_and_protection_A"] + max(r["filter_A"] for r in rows)
            + (power + mode["unmodeled_W"])/mode["rail_V"])


def resistance(part, temp, alpha, start):
    spec = part["dcr_mohm"]
    factor = 1 + alpha*(temp - start)
    vals = {k: spec[k]*factor for k in ("minimum","typical","maximum") if k in spec}
    vals["screen"] = spec.get("model_top", spec["maximum"]) * factor
    if "minimum" in vals:
        for k, s in (("minimum",-1),("maximum",1)):
            close(vals[k], vals["typical"] * (1+s*spec["tolerance_fraction"]))
    assert vals["screen"] >= vals["maximum"] >= vals.get("typical",vals["maximum"]) > 0
    return vals


def compare(data, pilot, other):
    cfg = data["model"]
    offer = pilot["available_A"]
    switch = data["amplifier"]["resistance_test"]["typ_mohm"]
    modes = pilot["scenarios"]
    nominal, = [s for s in modes if not s["right_enabled"] and s["rail_V"] == 15 and not s["unmodeled_W"]]
    rows = cycles(pilot["record"], switch)
    for mode in modes:
        close(draw(rows, mode, switch + 1000*pilot["record"]["choke_ohm_each"]), mode["peak"]["A"])
    trials = {}
    channels = []
    for pair in other["pairs"]:
        for label in ("before", "after"):
            g = pair[label]
            r = g["record"]
            j = cycles(r, switch)
            leg = switch + r["choke_ohm_each"]*1000
            close(draw(j, nominal, leg), g["nominal"]["peak"]["A"])
            close(draw(j, nominal, switch), g["fixed_current_without_choke_loss_A"])
            addr = f"{r['case']}/{r['variant']}"
            trials[addr] = j
            channels.append(dict(key=addr, leg_mohm=leg, margin_V=r["margin_V"], draw_mA=1000*draw(j, nominal, leg),
                                 rms_A=max(c["rms_A"][k] for c in r["cycles"] for k in ("positive","negative")),
                                 peak_A=max(c["peak_A"] for c in r["cycles"]),
                                 ideal_chokes_mA=1000*draw(j, nominal, switch)))
    assert len(trials) == 4
    assert all(row["ideal_chokes_mA"] > offer*1000 for row in channels)
    assert [r["margin_V"] > 0. for r in channels] == [True, False, True, False]
    # Deliberate cross-combination. Both waveform edges can be paired with either choke temperature.
    caps = []
    for extra, right, more in ((0,False,0.), (25,False,.2), (30,False,.2), (35,True,.2)):
        for mode in modes:
            if mode["right_enabled"] != right or mode["unmodeled_W"] != more:
                continue
            caps.append(dict(added_mA=extra, right_on=right, overhead_W=more, rail_V=mode["rail_V"],
                    pilot_mohm=limit(rows, mode, offer, extra),
                    all_four_mohm=min(limit(v, mode, offer, extra) for v in trials.values())))
    assert len(caps) == 12
    assert max(row["pilot_mohm"] for row in caps if not row["added_mA"]) < switch
    links = {}
    for p in data["chokes"]:
        dcr = p["dcr_mohm"]
        start = dcr.get("reference_trials_C", [dcr["reference_C"]])
        values = []
        for t0 in start:
            for t in cfg["temperatures_C"]:
                d = resistance(p, t, cfg["alpha_per_K"], t0)
                pair_power = max(r["sum_A2"] for r in rows) * d["screen"]
                entry = dict(reference_C=t0, temperature_C=t, dcr_mohm=d,
                             pilot_pair_mW=pair_power,
                             worst_pair_mW=max(r["sum_A2"] for v in trials.values() for r in v) * d["screen"],
                             limits_mohm={}, trials=[])
                for add in cfg["increment_trials_mA"]:
                    entry["limits_mohm"][str(add)] = min(k["all_four_mohm"] for k in caps if k["added_mA"] == add) - d["screen"]
                for sw in cfg["switch_trials_mohm"]:
                    leg = sw + d["screen"]
                    upper = []
                    for active in (False,True):
                        upper.append(1000 * (max(draw(v, s, leg) for v in trials.values() for s in modes
                                        if s["right_enabled"] == active and s["unmodeled_W"] == .2) - offer))
                    entry["trials"].append(dict(switch_mohm=sw, leg_mohm=leg, pilot_15V_mA=1000*draw(rows,nominal,leg),
                                    required_extra_off_mA=upper[0], required_extra_on_mA=upper[1]))
                    for delta, k in ((25,0), (30,0), (35,1)):
                        assert (sw <= entry["limits_mohm"][str(delta)]) == (upper[k] <= delta)
                values.append(entry)
        links[p["part"]] = values
    return dict(pilot=rows, available_mA=offer*1000, channel_checks=channels, cap_leg=caps, alternatives=links)

def lower_trials(data):
    """Compare DCR and the ratio of constant volt-second current steps. Do not reuse a waveform."""
    lower, cfg = data['lower'], data['model']
    allowance = lower['fraction']
    nominal = cfg['LC']['nominal_uH']
    assert allowance == .20 and {i["L_uH"] for i in lower["chokes"]} == {6.5, 6.8, 7.8, 8.2}
    result = {}
    originals = {i["part"]: i for i in data['chokes']}
    for item in lower['chokes']:
        source = originals.get(item['ref'], {})
        assert item.get('primary',source.get('primary', '')).startswith('https://')
        if item['ref']:
            assert item['ref'] in originals
        spec = item['dcr_mohm']
        ref = spec.get("reference_trials_C", [spec["reference_C"]])
        rows = []
        for t0 in ref:
            for t in cfg['temperatures_C']:
                d = resistance(item, t, cfg['alpha_per_K'], t0)
                rows.append(dict(reference_C=t0, temperature_C=t, dcr_mohm=d))
        nominal_L = item['L_uH']
        L = [nominal_L*(1 + k*allowance) for k in (-1,0,1)]
        ratios = [nominal / l for l in L]
        for a,b in zip(ratios,L,strict=True):
            close(a*b,nominal)
        assert ratios[0] > ratios[1] > ratios[2] > 0
        result[item['part']] = dict(L_low_nom_high_uH=L, step_vs_10uH=ratios, trials=rows)
    return result
