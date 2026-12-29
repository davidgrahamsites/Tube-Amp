"""CB-473. Translate the protected reader's actual endpoint bounds into wet voltage."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from unittest.mock import patch
import settled_bias
import sys

import check_panel_wet_calibration as cal

# This is the rounded 1 kHz setting of CB-473, measured as the total
# feedback resistance. The final audit below checks its agreement.
RF_OHM=224468.66
OUT=cal.base.RESULTS/"panel-wet-commands.json"


def point(job):
    temp, v, reference=job
    edits=[(".temp 27",f".temp {temp}"),("VREF ref 0 5",f"VREF ref 0 {reference}")]
    settled=None
    if temp!=27:
        original=settled_bias.bias.deck
        with patch.object(settled_bias.bias,"deck",lambda case:cal.feedback(original(case),RF_OHM,10,())):
            settled=settled_bias.measure(dict(target=v,temperature=temp,trim_resistance=150000,trim_fraction=cal.TRIM))
        assert settled["status"]=="settled",(temp,v,settled["status"])
        settled.pop("log",None)
    seed=settled["final"]["acin"] if settled else None
    m,dc=cal.ac_cell(RF_OHM,v,changes=edits,seed_V=seed)
    if settled:
        assert abs(dc["out"]-settled["final"]["out"])<.0001,(temp,v,dc["out"],settled["final"]["out"])
    return (temp,v,reference),(m,dc,settled)


def main(sic,diode):
    control=json.loads((cal.base.RESULTS/"pedal-port-validation.json").read_bytes())
    mid=next(r for r in control["tolerance"] if r["fault"]=="healthy" and r["electrical_position"]==.5)
    lo,hi=mid["wet_command_range"]
    # The ±5 mV endpoint allowance is a measured-fixture trial budgeting reference,
    # switch, capacitor and return errors together; it is not a guaranteed DC error.
    jobs=[(27,(1-w)*5,5) for w in (0,.5,1,lo,hi)]+[(27,4.995,5),(27,.005,5)]
    jobs += [(temp,v,5) for temp in (0,70) for v in (0,2.5,5)]
    with ProcessPoolExecutor(max_workers=3,max_tasks_per_child=1) as pool:
        response=pool.submit(cal.previous.checked_host,(sic,diode,"active",560)).result()[1][0]
        data=dict(pool.map(point,jobs))
    n=cal.NODES.index("speaker")
    nominal=abs(response["stock","tank"][3,n]); rows=[]
    for (temp,v,ref),(m,dc,settled) in data.items():
        out=cal.base.connect(response,m,"tank")
        rows.append(dict(cell_temp_C=temp,target_V=v,Vref=ref,legacy_relative_1k_fraction=float(abs(out[3,n])/nominal),
                         wet_out_DC_V=dc["out"],independent_settled=settled))
    levels={round(1-r["target_V"]/5,6):r["legacy_relative_1k_fraction"] for r in rows if r['cell_temp_C']==27}
    routes=[dict(**s,modeled_1k_wet_to_old_max=levels[s['wet_command']]) for s in control["selector_states"]]
    assert len(routes)==36 and all(x["wet_command"]==x["panel_position"] for x in routes if not x["inserted"] or x["toggle"]=="panel")
    print(f"Independent fresh-process full-toe result {levels[1]:.9f} of stock",flush=True)
    # Compare independent DC initializations against the proposed mechanical
    # setup tolerance. The actual residual is retained, including disagreement
    # beyond the resistance solver interpolation tolerance.
    assert abs(levels[1]-1)<.005,levels[1]
    wiper=[cal.large_signal(257000,8,1000,12,10000),cal.large_signal(257000,10,1000,12,110000)]
    OUT.write_text(json.dumps(dict(checkpoint="CB-473",hardware_verified=False,native_adopted=False,rounded_matched_feedback_ohm=RF_OHM,
         control_source_sha256=cal.previous.file_hash(cal.base.RESULTS/"pedal-port-validation.json"),scope="Small-signal. Amplifier held at 27 C while the gain-cell temperature is varied. Control command is settled DC. The 5 mV inward endpoint errors are sensitivity cases.",rows=rows,
         fresh_full_toe_residual=levels[1]-1,maximum_track_transients=wiper,controls=routes,source_midpoint_wet_duty_bounds=mid["wet_command_range"]),indent=2)+"\n")
    for r in rows: print({k:v for k,v in r.items() if k!="independent_settled"},flush=True)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:3]))
