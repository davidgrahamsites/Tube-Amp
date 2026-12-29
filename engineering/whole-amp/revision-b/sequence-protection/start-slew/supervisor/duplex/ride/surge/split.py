"""Screen electrically separate fuses. Keep common conductors and repeat pulses visible."""
from math import sqrt
import numpy as np
from magnet import excitation


def evaluate(mode, source):
    selector=mode["selector_V"]
    small=selector==120
    main=mode["fuses"][0]
    assert main["rating_A"]==(6.3 if small else 3.15)
    aux=source["fuse"]["modes"][0]["candidates"]
    multi=next(f for f in aux if f["rating_A"]==6.3)
    limit=multi["example_budget_A2s"]
    coarse=excitation(selector,20)
    rows, sq, crest=excitation(selector,5)
    assert np.array_equal(coarse[0],rows)
    delta=abs(max(coarse[1])/max(sq)-1)
    assert delta<.001
    magnetic=max(max(sq),max(coarse[1]))
    peak=max(max(crest),max(coarse[2]))
    branch=main["trials"][-2]
    early=sqrt(branch["start_A2s"])+sqrt(magnetic)
    # Add the same 0.10 Arms allowance as the common-fuse comparison.
    t2=(early+.1*sqrt(.1))**2
    t1=(sqrt(mode["T1_A2s"])+.1*sqrt(.1))**2
    assert t1<main["budget_A2s"] and t2<limit
    budget=[main["budget_A2s"],limit]
    # Controls use no cooling, identical 100 ms bounds, and no assumed start phasing.
    repeats=[dict(n=n,main_A2s=n*t1,aux_A2s=n*t2,main_within=bool(n*t1<=budget[0]),
                  aux_within=bool(n*t2<=limit)) for n in (1,2,3,4)]
    assert repeats[0]["main_within"] and not repeats[1]["main_within"]
    coincidence=((sqrt(mode["T1_A2s"])+early+.1*sqrt(.1))**2)
    # The true waveform cross terms are unknown. Do not set motor or contact
    # making ratings by comparing RMS figures directly to instantaneous peaks.
    peak_aux=peak+mode["T2_peak_A"]+mode["ideal_resistor_peak_A"][1]
    a=mode["T1_run_A"]
    b=mode["T2_run_A"]+mode["typical_input_A"]+.1
    # Additional hot path allowance per switched live. Common neutral is shared.
    extra_ohm=.05
    lead=extra_ohm*(a**2+b**2+(a+b)**2)
    # Low-line bolted secondary example, upper resistance and full winding.
    # Full load equivalent copper from 9% typical, times 1.25 and a separate hot factor.
    equivalent=(115 if small else 230)**2/100*.09*1.25*1.30
    short=.90*selector/(equivalent+.1)
    return dict(selector=selector,magnetic_runs=len(rows),max_change_fraction=delta,
         peak_excitation_A=peak,excitation_A2s=magnetic,energy_corner=rows[sq.argmax()].tolist(),
         common_envelope_A2s=coincidence,branches_A2s=[t1,t2],budgets_A2s=budget,repeat=repeats,
         remaining_A2s=[budget[0]-t1,limit-t2],main_fuse_A=main["rating_A"],aux_fuse_A=6.3,
         aux_comparison=[dict(rating_A=f["rating_A"],budget_A2s=f["example_budget_A2s"],
                              within=bool(f["example_budget_A2s"]>=t2)) for f in aux if f["rating_A"]>=3.15],
         allowed_magnetic_A2s=(sqrt(limit)-sqrt(branch["start_A2s"])-.1*sqrt(.1))**2,
         peak_aux_A=peak_aux,common_peak_A=mode["T1_peak_A"]+peak_aux,
         working_main_A=a,working_aux_A=b,working_shared_A=a+b,
         lead_W=lead,lead_drop_main_V=(2*a+b)*extra_ohm,lead_drop_aux_V=(2*b+a)*extra_ohm,
         terminal_loss_V_at_fuse_rating=.1,extra_holder_W_at_rating=.63,
         hot_aux_short_A=short,hot_aux_multiple=short/6.3,
         pole_estimate_W=.00225*(5*a*a+2*mode["T2_run_A"]**2))


def thermal():
    # Requirements at the actual thermal link. No inferred bond or breaking rating.
    pairs=[]
    for name, held, cutoff, ambient, rise, cap in (("T2",98,113,40,45,130),
                                                     ("resistor",200,216,50,115,250)):
        expected=ambient+rise
        pairs.append(dict(location=name,ambient_C=ambient,rise_K=rise,example_C=expected,
                          hold_target_C=held,hold_margin_K=held-expected,trip_ceiling_C=cutoff,
                          protected_limit_C=cap,allowed_lag_K=cap-cutoff,
                          plus_20K_hold_margin_K=held-expected-20))
    # A short after the resistor bank can leave too little current to open F-AUX promptly.
    # The series 5.6 ohm branches cannot replace an independently rated fault cutoff.
    current=108/(4*6.16)
    assert current<6.3
    stress=242/(3*5.04)
    return dict(links=pairs,short_low_A=current,short_low_each_W=current**2*6.16,
                short_high_one_missing_A=stress,short_high_each_W=stress**2*5.04,
                time_to_4p14J_ms=4140/(stress**2*5.04))



def mitigation(calculated):
    # LRS fuse alone does not establish safe resistor overload clearing.
    worst=calculated["guarded_each_W"]
    p=thermal()
    a=1.25
    budget=.29*3.2
    assert .758<budget and p["short_low_A"]/a<4
    # Compare the 5.6 ohm AC05-CS envelope to the plotted 1-9.1 ohm energy curve.
    # Limit the read-off to 30 J for this screen, with no repetitive-pulse credit.
    check=dict(additional_LRS_rating_A=a,additional_LRS_budget_A2s=budget,
               low_multiple=p["short_low_A"]/a,low_next_guaranteed_bin=2.75,
               low_80s_upper_J=80*p["short_low_each_W"],fusible_P40_W=5,
               single_pulse_screen_J=30,fusible_100W_45s_J=4500,
               pulse_screen_s_at_high=30/p["short_high_each_W"],
               pulse_screen_s_at_low=30/p["short_low_each_W"],
               doubled_pulse_J=2*calculated["first_10ms_each_J"],
               max_ambient_C_for_assumed_115K_rise=200-115,
               requested_resistor_to_ambient_K_W=(200-50)/worst,
               requested_T2_ambient_C=98-45,
               thermal_controls=[dict(lag_K=n, T2_ok=113+n<130, bank_ok=216+n<250)
                                 for n in (10,20,40)])
    assert check["doubled_pulse_J"]<30 and worst<5
    return check
