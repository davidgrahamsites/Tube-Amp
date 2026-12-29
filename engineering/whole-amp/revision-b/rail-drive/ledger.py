"""Rebuild the 61 component loads on the sealed B geometry at an explicit local supply."""
from dataclasses import dataclass
from pathlib import Path
from functools import lru_cache
from math import fsum
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
Y=ROOT/"return-carrier/revision-b/analysis"
sys.path.insert(0,str(Y))
import loads_b as model
from loads_b import first,wires,control

VHIGH=15.75
NAMES=("B","equal")
CLOSE=first.support.close


@dataclass(frozen=True)
class Drive:
    code:str
    khz:int
    rail:float
    pedal:float
    kind:str
    gram:np.ndarray | None=None
    case:dict | None=None
    trace:str | None=None
    delivered:float=0.


def support(v,stress,ideal,kind):
    assert kind in NAMES and v.rail in (15.,VHIGH)
    # The filter meter includes the ideal divider. Subtract it at the voltage of this run.
    spec=dict(first.D["spec"],prior_pedal_Vpk=v.pedal,rail_V=v.rail)
    data=dict(first.D,spec=spec)
    start=first.support.scenario(data,v.case,stress)
    dc=control.dc_state(kind,stress,v.rail,ideal)
    heat=dict(start["support_W"],**dc["loss"])
    current=start["support_rail_A"]-start["control_A"]+dc["current_A"]
    pins=start["U2_signal_input_W"]+dc["pin_W"]
    total=fsum(heat.values())
    CLOSE(current*v.rail+start["J1_import_W"],total+pins+dc["outside_W"])
    assert len(heat)==61 and min(heat.values())>=0.
    op=dict(start,support_W=heat,support_rail_A=current,support_total_W=total,
            control_A=dc["current_A"],control_V=dc["V"],J4_A=dc["j4"],J5_A=dc["j5"],
            U2_control_input_W=dc["pin_W"],U2_pin_W=pins,external_contacts_W=dc["outside_W"])
    return op,dc


@lru_cache(maxsize=12)
def calm(khz,stress,rail):
    # Linear symmetric idle: every current scales with V. The constant coordinate stays one.
    base,rs,rl=first.at_rest(khz,stress)
    scale=np.diag([rail/15]*6+[1.])
    mat=scale@base@scale
    assert abs(mat[2,2])<1.e-12 and abs(mat[5,-1]*rail-2*(rs+rl)*mat[0,0])<2.e-8
    return mat,rs,rl


def route(reader,v,op,ctrl,gram,feed,extra,analog):
    # control.currents overwrites all five command matrices after building the filter phasors.
    small=control.currents(reader,op,ctrl,v.case)
    cu=0.
    for _ in range(6):
        planes=wires.planes(gram,feed,(extra+cu)/v.rail,analog/v.rail,op,ctrl)
        paths={**small,**planes}
        losses=first.copper(reader,paths)
        old,cu=cu,sum(losses.values())
    assert abs(cu-old)<1.e-11
    return cu,losses,paths


def allocate(reader,v,feed,stress,kind,ideal=False):
    assert v.khz in model.FREQUENCIES and feed in wires.SOURCES and v.code in model.CODES
    assert v.kind in ("reference","idle","direct","scaled")
    assert (v.code=="idle")==(v.case is None)==(v.gram is None)
    assert (v.rail==15.)==(v.kind=="reference")
    assert not ideal or stress
    op,ctrl=support(v,stress,ideal,kind)
    esr=first.CONFIG["dynamic"]["C17_C18_ESR_ohm"][2 if stress else 1]
    rest,rs,rl=calm(v.khz,stress,v.rail)
    idle=first.total_lc(rest,rs,rl,esr)
    center=np.eye(7)
    center[5,-1]=-rest[5,-1]
    zero=center@rest@center.T
    ac_idle=sum(first.copper(reader,wires.planes(zero,feed,0.,0.)).values())
    rem=op["U2_idle_bundle_W"]-sum(idle.values())-ac_idle
    assert rem>0 and ac_idle>0
    m=rest
    embedded=0.
    if v.case is not None:
        m=v.gram
        q=v.case["request"]
        assert q["grade"]=="three" and q["R4_ohm"]==5100 and q["Cg_pF"]==784.
        rs,rl=q["switch_ohm"],q["choke_ohm"]
        wire=q["copper"]
        embedded=wire["actual_before_ohm"]*(m[0,0]+m[1,1])+wire["actual_pair_ohm"]*m[2,2]
    assert np.min(np.linalg.eigvalsh(m))>-1.e-10 and abs(m[6,6]-1)<1.e-9
    lc=first.total_lc(m,rs,rl,esr)
    parts=op["support_W"].copy()
    assert all(parts[f]==0. for f in lc)
    parts.update(lc)
    n=2 if stress and v.case is not None else 0
    core=first.EXTRAS["choke_excess_W_each"][n]
    chip=first.EXTRAS["chip_excess_W"][n]
    analog=op["U2_AVCC_reserve_W"] if stress else 0.
    parts["U2"]+=rem+op["U2_pin_W"]+chip+analog
    parts["L1"]+=core
    parts["L2"]+=core
    extra=rem+2*core+chip+lc["C17"]+lc["C18"]-embedded
    cu,nets,paths=route(reader,v,op,ctrl,m,feed,extra,analog)
    total=sum(parts.values())+cu
    current=m[5,-1]+op["support_rail_A"]+(extra+cu+analog)/v.rail
    outside=v.rail*m[5,-1]-lc["U2"]-lc["L1"]-lc["L2"]-embedded
    residual=v.rail*current+op["J1_import_W"]-op["external_contacts_W"]-outside-total
    assert abs(residual)<1.e-8 and outside>=-1.e-7 and len(parts)==61 and min(parts.values())>=0
    if v.case is None:
        assert abs(total-(op["U2_idle_bundle_W"]+op["support_total_W"]+op["U2_pin_W"]+analog+cu-ac_idle))<1.e-8
    else:
        assert outside>v.delivered>0
    name=model.name(reader.mode,v.code,v.khz,feed,stress,kind)
    if v.kind!="reference":
        name="high-"+v.kind+("-increased" if v.pedal>1.35 else "")+"-"+name+("-ideal" if ideal else "")
    row=dict(code=v.code,frequency_khz=v.khz,feed=feed,stress=stress,foil=reader.mode,trace=v.trace,
        controls=kind,control_nominal_ohm=control.OPTIONS[kind],contact_and_pin_model=ctrl,
        parts_W=parts,copper_by_net_W=nets,copper_W=cu,total_board_W=total,active_rail_A=current,
        idle_switch_and_LC_W=idle,idle_AC_copper_W=ac_idle,remaining_idle_W=rem,
        U2_pin_W=op["U2_pin_W"],added_AVCC_W=analog,additional_unknown_W=2*core+chip,
        copper_in_deck_W=embedded,C_ESR_ohm=esr,switch_ohm=rs,choke_ohm=rl,
        excess_W_each=core,feed_rms_A=float((m[5,5]-m[5,-1]**2)**.5),off_board_and_storage_W=outside,
        receiving_port_W=v.delivered,import_W=op["J1_import_W"],contacts_W=op["external_contacts_W"],
        residual_W=residual,unassigned_nets=sorted(reader.items.keys()-paths.keys()),
        rail_V=v.rail,pedal_Vpk=v.pedal,kind=v.kind,ideal_contact=bool(ideal or not stress),
        U1_filter_meter_A=v.case["cycles"][0]["filter_A"] if v.case else None,
        U1_A=op["U1_A"],mid_V=op["mid_V"],idle_envelope_W=op["U2_idle_bundle_W"],
        pulse_output_W=v.rail*m[5,-1],hardware_verified=False,release=False)
    return first.Record(name,row,paths)
