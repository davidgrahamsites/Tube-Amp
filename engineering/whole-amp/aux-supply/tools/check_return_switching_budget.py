"""Quantify the supply allowance for a TPA3128D2 effects-return winding driver."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json

from check_return_transformer_load import RESULTS, limiting_corners, replay


def source_margin(coil, watts):
    # Compare each real coil state at its own supply voltage with BOTH source
    # budgets. Combining unrelated maximum watts and amps would hide the limit.
    return [dict(rail_V=r["rail_V"], energized=r["energized"],
                 remaining_W=coil["source_budget_W"]-r["power_W"]-watts,
                 remaining_A=coil["source_budget_A"]-r["current_A"]-watts/r["rail_V"])
            for r in coil["rows"]]


def main():
    paths = [RESULTS.parents[1]/"simulation/transformer-return-window.json",
             RESULTS/"dual-cutoff-feed.json",RESULTS/"fused-bank-feed.json",
             RESULTS/"repacked-bank-copper.json",RESULTS/"primary-coil-budget.json"]
    window, base, fused, mesh, coil = [json.loads(p.read_bytes()) for p in paths]
    winding, = [c for c in window["candidates"] if c["configuration"].startswith("Hammond")]
    tone = max(window["strong_sines"],key=lambda r:r["high_winding_Ipk_A"])
    assert tone["Hz"] == 20000
    amps_high = tone["high_winding_Ipk_A"]
    amps_low = amps_high*winding["ratio"]
    high_copper = amps_high**2*182/2
    low_copper = amps_low**2*.379/2
    bridge = amps_low**2*(2*.09)/2
    audio = tone["real_W"]+high_copper+low_copper+bridge
    # Table 6.5 provides typical whole-device idle current at 12 and 24 V.
    def idle(v):
        return .017+(v-12)*(.023-.017)/(24-12)
    normal = idle(15)+audio/15
    trials = [("existing source","none",0.),("switching driver, idle","positive_regulated",idle(15)),
              ("switching driver, full tone","positive_regulated",normal),
              ("full tone plus 0.20 W loss sensitivity","positive_regulated",normal+.20/15)]
    corners = limiting_corners(base,fused,mesh)
    with ProcessPoolExecutor(max_workers=2) as pool:
        pairs = list(pool.map(replay,[(*case,*trial) for trial in trials for case in corners]))
    control = []
    for efficiency in (.80,.90):
        required = (audio+12*idle(12))/efficiency
        margins = source_margin(coil,required)
        residual_load = min(min(r["remaining_W"], r["rail_V"]*r["remaining_A"]) for r in margins)*efficiency
        control.append(dict(route="separate 24-to-12 V converter",efficiency=efficiency,
                            input_W=required, source_margins=margins,additional_output_loss_allowance_W=residual_load))
    direct = []
    for r in coil["rows"]:
        v=r["rail_V"]
        w=audio+v*idle(v)
        direct.append(dict(rail_V=v,energized=r["energized"],driver_input_W=w,
                           remaining_W=coil["source_budget_W"]-r["power_W"]-w,
                           remaining_A=coil["source_budget_A"]-r["current_A"]-w/v))
    result=dict(checkpoint="CB-380",hardware_verified=False,part="TPA3128D2",
                datasheet="https://www.ti.com/lit/ds/symlink/tpa3128d2.pdf",
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},
                installed_load_W=tone["real_W"],high_copper_W=high_copper,low_copper_W=low_copper,
                bridge_conduction_W=bridge,load_plus_losses_W=audio,
                full_tone_15V_A=normal,aux_cases=pairs,control_direct=direct,control_converter=control,
                scope="Recovered 20 kHz steady sine at the installed receiver. Ideal current reflection, typical room-temperature copper and two 90 mOhm bridge paths. Idle-current interpolation or slight extrapolation near 24 V. No core, switching-ripple, filter, converter standby or modulation-dependent losses included. The 24 V source calculations preserve all coil loads and require an independently justified signal/power isolation interface.")
    (RESULTS/"return-switching-budget.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
