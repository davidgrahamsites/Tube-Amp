"""CB-441. Screen the two fitted RC sections against the three existing JR1 windows."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

import numpy as np

from check_return_equalizer_trim import assemble
from check_return_bridge_waveform import SIM
from return_filter_ports import TONES, ports, changed_command
from return_pedal_reference import checked_models, fixture_hash

PART = re.compile(r"^(?P<name>[RC]eq[12]_\w+) (?P<nodes>\S+ \S+) (?P<value>[\d.]+)(?P<unit>p?)$",re.M)
# Initial tolerance plus a 60 K temperature excursion, signed independently.
GRADES = {"ordinary":(.01+100e-6*60,.05+30e-6*60), "precision":(.001+25e-6*60,.01+30e-6*60),
          "measured":(.001+25e-6*60,.001+30e-6*60)}
# Optional small-value parallel capacitor. The fitted 100 pF case is one part.
CAPS=((91,0),(91,2.2),(91,3.3),(91,4.7),(100,0))
TRIM_NAME="Ceq1_c20"


def apply_parts(deck, parts):
    def value(m):
        name=m["name"]
        return f'{name} {m["nodes"]} {parts[name]:.12g}{m["unit"]}'
    assert {m["name"] for m in PART.finditer(deck)}==set(parts)
    return PART.sub(value,deck)


def nominal_parts(deck, cap):
    values={m["name"]:float(m["value"]) for m in PART.finditer(deck)}
    assert len(values)==20
    values[TRIM_NAME]=sum(cap)
    return values


def values_at(nominal,cap,grade,signs):
    rt,ct=GRADES[grade]
    values={}
    for n,x in nominal.items():
        tolerance=x*(rt if n[0]=="R" else ct)
        if n==TRIM_NAME and cap[1]:
            # Small trims have an assigned absolute initial tolerance.
            # The measured grade uses the capacitance of the assembled pair.
            tolerance=x*ct if grade=="measured" else cap[0]*ct+.1+cap[1]*30e-6*60
        values[n]=x+signs[n]*tolerance
    return values


def model_paths(files):
    spec=json.loads((SIM/"return-equalizer-trim.json").read_bytes())
    return checked_models(spec,*map(Path,files))


def main(files):
    models=model_paths(files)
    base=assemble(models,91)
    trim=SIM/"return-equalizer-trim.json"
    ref=json.loads(trim.read_bytes())["rows"]
    window=json.loads((SIM/"transformer-return-window.json").read_bytes())
    limits={r["Hz"]:r["receiver_Vpk"] for r in window["strong_sines"] if r["state"]=="active"}
    pulse=json.loads((SIM/"return-pedal-pwm.json").read_bytes())
    prev=[r for r in pulse["rows"] if r["cap_pF"]==91 and r["max_step_ns"]==5]
    guarded=min(r["receiver_fundamental_Vpk"] for r in prev)
    clear=max(r["receiver_fundamental_Vpk"] for r in prev)
    groups={}
    for m in PART.finditer(base):
        groups.setdefault(tuple(m["nodes"].split()),[]).append(m["name"])
    names=list(groups.values())
    assert len(names)==16 and all(len({n[0] for n in g})==1 for g in names)
    is_cap=np.array([g[0].startswith("C") for g in names])
    def pack(values):
        return np.array([sum(values[n] for n in g) for g in names])
    anchor=pack(nominal_parts(base,(91,0)))
    z,out,ref_v,cmd=ports(base,list(groups))
    ac_ref=np.abs(cmd)
    anchors=[]
    for hz in TONES:
        r=min((r for r in ref if r["Hz"]==hz and r["stage1_feedback_cap_pF"]==91),key=lambda x:x["max_step_ns"])
        anchors.append([guarded,clear] if hz==20000 else [r["receiver_fundamental_Vpk"]]*2)
    anchors=np.array(anchors)
    patterns=((np.arange(2**len(names))[:,None] >> np.arange(len(names))) & 1).astype(bool)
    rows=[]
    for cap in CAPS:
        nominal=nominal_parts(base,cap)
        for grade in GRADES:
            low=values_at(nominal,cap,grade,dict.fromkeys(nominal,-1))
            high=values_at(nominal,cap,grade,dict.fromkeys(nominal,1))
            lo,hi=pack(low),pack(high)
            extrema=np.zeros((len(TONES),2))
            selected=np.zeros_like(extrema,dtype=int)
            for k,hz in enumerate(TONES):
                ratios=[]
                for offset in range(0,len(patterns),512):
                    vals=np.where(patterns[offset:offset+512],hi,lo)
                    result=changed_command(z[k],out[k],ref_v[k],cmd[k],anchor,vals,is_cap,hz)
                    ratios.extend(np.abs(result)/ac_ref[k])
                selected[k]=[np.argmin(ratios),np.argmax(ratios)]
                extrema[k]=np.asarray(ratios)[selected[k]]*anchors[k]
            cases={}
            for k,hz in enumerate(TONES):
                for side,idx in enumerate(selected[k]):
                    cases.setdefault(int(idx),[]).append(f'{hz} Hz {"high" if side else "low"}')
            tested=[]
            for idx,labels in cases.items():
                values={n:(high if patterns[idx,gi] else low)[n] for gi,g in enumerate(names) for n in g}
                tested.append(dict(index=idx,labels=labels,values=values))
            margins=[min(extrema[k,0]-limits[h][0],limits[h][1]-extrema[k,1]) for k,h in enumerate(TONES)]
            rows.append(dict(cap_pF=list(cap),grade=grade,corner_count=len(patterns),endpoint_Vpk=extrema.tolist(),
                             low_indices=selected[:,0].tolist(),high_indices=selected[:,1].tolist(),
                             margin_by_tone_V=margins,minimum_margin_V=min(margins),corners=tested))
            print(cap,grade,[round(m,2) for m in margins],flush=True)
    paths=[Path(__file__),trim,SIM/"return-pedal-pwm.json",SIM/"transformer-return-window.json",
           Path(__file__).with_name("return_filter_ports.py"),Path(__file__).with_name("check_return_equalizer.py"),Path(__file__).with_name("check_return_equalizer_trim.py")]
    record=dict(checkpoint="CB-441",hardware_verified=False,frequencies_Hz=TONES,target_Vpk=limits,grades=GRADES,
                effective_branch_groups=names,reference_JR1_Vpk=anchors.tolist(),reference_deck=fixture_hash(base),rows=rows,
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},
                scope="All 65536 high/low combinations of 16 effective branches of the fitted RC pair, at three frequencies. Parallel capacitors are summed. Updated linear impedances use the authenticated nominal vendor operating point. Mixed tolerances on a parallel pair can lie between the evaluated endpoints. Interior extrema, device corners and a changed operating point are not bounded. The AC command ratio scales nominal nonlinear receipts and nominates direct large-signal comparisons. Buffer, couplings, silicon, wiring and winding are held fixed.")
    (SIM/"return-filter-parts.json").write_text(json.dumps(record,indent=1,allow_nan=False)+"\n")


if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("models",nargs=3)
    main(args.parse_args().models)
