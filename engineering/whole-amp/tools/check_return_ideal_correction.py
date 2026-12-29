"""Bound the power and drive voltage required to correct the CB-383 return."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

SIM=Path(__file__).resolve().parents[1]/"simulation"
PARTIALS=20


def peak(phasors):
    # 4096 phase samples in one period bound the sampled peak tightly for 20
    # harmonics. No unrepresented harmonic is available to flatten the peaks.
    n=4096
    bins=np.zeros(n//2+1,dtype=complex)
    bins[1:len(phasors)+1]=phasors*n/2
    return float(max(abs(np.fft.irfft(bins,n=n))))


def clipped(ref, response, budget, rail):
    wave=np.asarray(ref["wave_V"]["fx_return"])
    ref_spectrum=2*np.fft.rfft(wave-wave.mean())[1:PARTIALS+1]/len(wave)
    harmonics=[response[k*5000] for k in range(1,PARTIALS+1)]
    transfer=np.array([complex(*r["receiver_per_drive"]) for r in harmonics])
    conductance=np.array([r["drive_admittance_S"][0] for r in harmonics])
    assert min(conductance)>0
    drive=ref_spectrum/transfer
    def watts(u):
        return float(np.dot(conductance,abs(u)**2)/2)
    power=watts(drive)
    # Optimistic least-squares residual with only the real-power constraint.
    # A physical implementation additionally needs voltage, bandwidth and stability.
    weights=conductance/abs(transfer)**2
    def corrected(multiplier):
        return drive/(1+multiplier*weights)
    optimal=drive
    if power>budget:
        lo,hi=0.,np.sqrt(power/budget)/min(weights)
        for _ in range(64):
            mid=(lo+hi)/2
            if watts(corrected(mid))>budget:
                lo=mid
            else:
                hi=mid
        optimal=corrected(hi)
        assert abs(watts(optimal)-budget)<1e-9
    scale=min(1.,rail/peak(drive),np.sqrt(budget/power))
    return dict(rail_V=ref["rail_V"],corner=ref["corner"],exact_in_band_drive_Vpk=peak(drive),
                exact_in_band_drive_W=power,exact_in_band_fits=(power<=budget and peak(drive)<=rail),
                power_only_minimum_rms_error_pct=float(100*np.linalg.norm(transfer*optimal-ref_spectrum)/np.linalg.norm(ref_spectrum)),
                power_only_drive_Vpk=peak(optimal),power_only_drive_W=watts(optimal),
                uniform_feasible_rms_error_pct=100*(1-scale),uniform_feasible_drive_W=watts(scale*drive),
                uniform_feasible_drive_Vpk=peak(scale*drive))


def main():
    sources=[SIM/"return-bridge-waveform.json",SIM/"return-overload-replay.json",SIM/"domestic-return-windings.json",
             SIM.parent/"aux-supply/results/return-driver-feed.json"]
    bridge, native, limits, feed=[json.loads(p.read_text()) for p in sources]
    budget=limits["comparison_load_power_W"]
    rail=15.
    rows=[]
    for case in bridge["rows"]:
        response={r["Hz"]:r for r in case["response"]}
        tones=[]
        for t in case["strong"]:
            f=response[t["Hz"]]
            h=complex(*f["receiver_per_drive"])
            conductance=f["drive_admittance_S"][0]
            ceiling=float(min(rail,np.sqrt(2*budget/conductance))*abs(h))
            req=[v/abs(h) for v in t["target_range_Vpk"]]
            power=[v**2*conductance/2 for v in req]
            tones.append(dict(Hz=t["Hz"],target_Vpk=t["target_range_Vpk"],required_drive_Vpk=req,
                              required_W=power,optimistic_receiver_ceiling_Vpk=ceiling,
                              allowed_gain_multiplier=[v/t["receiver_Vpk"] for v in t["target_range_Vpk"]],
                              idle_and_unmodeled_loss_limit_A=feed["added_15V_A"]-power[1]/rail,
                              reaches_low=ceiling>=t["target_range_Vpk"][0],reaches_high=ceiling>=t["target_range_Vpk"][1]))
        refs=[r for r in native["rows"] if r["scale"]==1 and r["steps"]==384]
        rows.append(dict(state=case["state"],leakage_low_uH=case["leakage_low_uH"],tones=tones,
                         clipped=[clipped(r,response,budget,rail) for r in refs]))
    out=dict(checkpoint="CB-384",hardware_verified=False,source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in sources},
             available_drive_power_W=budget,optimistic_differential_rail_Vpk=rail,harmonics=PARTIALS,
             scope="Independent amplitude and phase correction for each harmonic. Delivered real power already includes modeled bridge, filter and winding copper. The 15 V differential peak bound is optimistic. No physical compensator, finite switching delay, current limit, core losses, switching losses, RF performance or THD inferred. The clipped lower bound omits voltage constraints; uniform scaling provides a separate constructive, sampled comparison.")
    high = [t for r in rows for t in r["tones"] if t["Hz"]==20000]
    lo = max(t["allowed_gain_multiplier"][0] for t in high)
    hi = min(t["allowed_gain_multiplier"][1] for t in high)
    out.update(rows=rows,common_20k_gain_lower=lo,common_20k_gain_upper=hi,common_gain_exists=lo<=hi,
               supply_15V_allocation_A=feed["added_15V_A"],
               worst_20k_idle_plus_unmodeled_loss_limit_A=min(t["idle_and_unmodeled_loss_limit_A"] for t in high))
    (SIM/"return-ideal-correction.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
