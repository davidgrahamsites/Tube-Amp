"""CB-450. Loaded passive TRS circuit, source selection and inverse wet command."""
from hashlib import sha256
from itertools import product
import json
import sys
from math import exp, expm1, log
from pathlib import Path

import numpy as np

MODULE = Path(__file__).resolve().parents[1]
BITS, PERIOD = 1023, 512
RING_WINDOW = (.42, .475)  # fraction of the 5 V ADC reference, not of the 2.5 V excitation
LIMITS = (.05, .95)
NAMES = ("drive","ring","tip","high","low","wiper")
FAULTS = ("healthy","open_ring","open_tip","open_sleeve","short_ring_sleeve",
          "short_tip_sleeve","short_tip_ring","unplugged")
SOURCE = {
    "pedal":"https://hotoneaudio.oss-cn-shenzhen.aliyuncs.com/prod/support/Ampero%20Press_Manual_EN_V01_210226.1629083094134.pdf",
    "jack":"https://www.neutrik.com/en/product/nmj6hcd2",
    "normals":"https://www.neutrik.com/media/8557/download/jacks---circuits.pdf?v=1",
    "switch":"https://www.ti.com/lit/ds/symlink/tmux1511.pdf",
    "excitation_buffer":"https://www.ti.com/lit/ds/symlink/tlv9061.pdf",
    "processor":"https://ww1.microchip.com/downloads/en/DeviceDoc/ATtiny1614-16-17-DataSheet-DS40002204A.pdf",
    "output_switch":"https://www.ti.com/lit/ds/symlink/ts5a3159.pdf",
}


def port(pot, travel, fault, supply, source_r, excitation, lead, end, on_r, pulldown):
    """Solve DC current paths at the jack and both ends of the three-conductor cable."""
    adm = np.eye(len(NAMES))*1e-10
    inj = np.zeros(len(NAMES))
    def resistor(first, second, ohm):
        i=NAMES.index(first)
        g=1/max(.0005,ohm)
        adm[i,i]+=g
        if second:
            j=NAMES.index(second)
            adm[j,j]+=g
            adm[i,j]-=g
            adm[j,i]-=g
    resistor("drive",None,source_r)
    inj[0]=excitation/source_r
    resistor("drive","ring",on_r)
    resistor("tip",None,pulldown)
    if fault!="unplugged":
        if fault!="open_ring":resistor("ring","high",lead)
        if fault!="open_sleeve":resistor("low",None,lead)
        if fault!="open_tip":resistor("tip","wiper",lead)
    resistor("high","wiper",(1-travel)*pot+end)
    resistor("wiper","low",travel*pot+end)
    for kind,nodes in (("short_ring_sleeve",("ring",None)),("short_tip_sleeve",("tip",None)),
                       ("short_tip_ring",("tip","ring"))):
        if fault==kind:resistor(*nodes,.05)
    voltage=np.linalg.solve(adm,inj)
    # Driving-point resistances feed the worst DC pin-leakage calculation.
    z=np.linalg.inv(adm)
    return dict(ring_V=float(voltage[0]),jack_ring_V=float(voltage[1]),tip_V=float(voltage[2]),
                excitation_V=excitation,feed_mA=1000*(excitation-voltage[0])/source_r,
                z_ring=float(z[0,0]),z_tip=float(z[2,2]),cross_ohm=float(z[0,2]),supply_V=supply)


def code(v, supply, error=0):
    return int(np.clip(np.rint(BITS*v/supply)+error,0,BITS))


def wet_count(ring,tip):
    """Invert loaded divider using ring feed current and the known 47 kOhm tip load."""
    rv,tv=ring/BITS,tip/BITS
    if not RING_WINDOW[0] <= rv <= RING_WINDOW[1]:
        return 0,False
    ratio=tv/rv
    if ratio<=LIMITS[0]:return 0,True
    if ratio>=LIMITS[1]:return PERIOD,True
    top_current=(.5-rv)/1000
    bottom_current=top_current-tv/47000
    top_arm=(rv-tv)/top_current
    bottom_arm=tv/bottom_current
    fraction=bottom_arm/(top_arm+bottom_arm)
    return int(np.clip(round(PERIOD*(fraction-LIMITS[0])/(LIMITS[1]-LIMITS[0])),0,PERIOD)),True


def nominal(pot,x,fault="healthy"):
    q=port(pot,x,fault,5,1000,2.5,.1,0,2,47000)
    count,valid=wet_count(code(q["ring_V"],5),code(q["tip_V"],5))
    return dict(pot_ohm=pot,electrical_position=x,fault=fault,**q,valid_ring=valid,wet_duty=count/PERIOD,
                commanded_target_V=5*(1-count/PERIOD))


def tolerance():
    samples={f:{x:[] for x in ([i/20 for i in range(21)] if f=="healthy" else (0,.5,1))} for f in FAULTS}
    for pot,supply,rs,exc_sign,lead,end,on_r,pd in product((8000,10000,12000),(4.75,5.25),(990,1010),
                     (-1,1),(.1,5),(0,100),(.1,4.5),(46530,47470)):
        excitation=supply*(.5+.0005*exc_sign)+.002*exc_sign
        for fault in FAULTS:
            for x in samples[fault]:
                q=port(pot,x,fault,supply,rs,excitation,lead,end,on_r,pd)
                # +/-1 uA MCU pin leakage screening assumption; add +/-50 nA switch on leakage.
                # Conservative extremes sum cross coupling and series resistor drops.
                e_ring=1.05e-6*(q["z_ring"]+q["cross_ohm"])+1e-6*1010
                e_tip=1.05e-6*(q["z_tip"]+q["cross_ohm"])+1e-6*(4747+4.5)
                for a,b in product((-1,1),repeat=2):
                    ring=code(q["ring_V"]+a*e_ring,supply,6*a)
                    tip=code(q["tip_V"]+b*e_tip,supply,6*b)
                    count,valid=wet_count(ring,tip)
                    samples[fault][x].append((ring/BITS,tip/BITS,count/PERIOD,valid))
    result=[]
    for fault,positions in samples.items():
        for x,values in positions.items():
            a=np.array(values)
            result.append(dict(fault=fault,electrical_position=x,combinations=len(a),
                measured_ring_fraction_range=[float(a[:,0].min()),float(a[:,0].max())],
                measured_tip_fraction_range=[float(a[:,1].min()),float(a[:,1].max())],
                wet_command_range=[float(a[:,2].min()),float(a[:,2].max())],
                ring_valid_count=int(a[:,3].sum())))
    return result


def panel(position):
    pot=10000.
    fraction=position/(1+pot*position*(1-position)/47000)
    # Invert loading of a known 10 k nominal linear panel pot by bisection.
    rv=code(5*fraction,5)/BITS
    low,high=0.,1.
    for _ in range(24):
        x=(low+high)/2
        if x/(1+pot*x*(1-x)/47000)<rv:low=x
        else:high=x
    estimate=(low+high)/2
    return int(np.clip(round(PERIOD*(estimate-LIMITS[0])/(LIMITS[1]-LIMITS[0])),0,PERIOD))


def motion():
    # Exact piecewise RC solution in the average domain; PWM ripple bounded separately.
    tau=.047
    records=[]
    for name,segments in (("toe_to_unplugged_panel_heel",((0,0),(.008,5),(.25,5))),
                          ("tip_ring_contact_before_valid",((0,5),(.003,0),(.25,5))),
                          ("opposite_positions_contact_bounce",((0,5),(.001,0),(.003,5),(.006,0),(.009,5),(.25,0))),
                          ("cold_capacitor_default_dry",((0,0),(.25,5)))):
        prev,val=segments[0]
        trace=[(prev,val)]
        for t,command in segments[1:]:
            val=command+(val-command)*exp(-(t-prev)/tau)
            trace.append((t,val));prev=t
        records.append(dict(name=name,segments_end_s_and_demand_V=segments,response_end_s_and_target_V=trace))
    periods=1/31250.
    rp=[]
    for t in (.047*.99*.9,.047,.047*1.01*1.1):
        a=exp(-periods/(2*t))
        rp.append(dict(tau_s=t,step_10_90_ms=1000*t*log(9),step_99_ms=-1000*t*log(.01),
                       pwm_midpoint_peak_to_peak_mV=5000*(-expm1(-periods/(2*t)))/(1+a)))
    return dict(simulated_transitions=records,pwm=rp,maximum_command_slope_nominal_V_per_s=5/tau,
                false_toe_contact_3ms_max_demand_change_V=5*(1-exp(-.003/tau)),
                cold_dry_target_4p9_V_time_ms=-1000*tau*log(.02))


def spice_check(rows):
    """Independently specify the passive jack circuit as an ngspice DC deck."""
    sys.path.insert(0,str(MODULE.parent/"tools"))
    import spice_runtime as sp
    tested=[]
    for row in rows:
        if row["pot_ohm"]!=10000:
            continue
        x,fault=row["electrical_position"],row["fault"]
        deck=["Loaded expression port", "Vexc ref 0 2.5","Rlimit ref feed 1000","Rmux feed ring 2",
              "Rtip tip 0 47k",f"Rhi hi w {max(.0005,10000*(1-x))}",f"Rlo w lo {max(.0005,10000*x)}",
              ".options rshunt=1e10"]
        if fault!="unplugged":
            for name,line in (("open_ring","Rrc ring hi .1"),("open_tip","Rtc tip w .1"),("open_sleeve","Rsc lo 0 .1")):
                if name!=fault:
                    deck.append(line)
        shorts={"short_ring_sleeve":"ring 0", "short_tip_sleeve":"tip 0", "short_tip_ring":"tip ring"}
        if fault in shorts:
            deck.append("Rfault "+shorts[fault]+" .05")
        text="\n".join([*deck,".end"])
        sp.load(text);sp.cmd("op")
        measured=[float(sp.vector(f"v({n})")[0]) for n in ("feed","ring","tip")]
        delta=max(abs(a-row[b]) for a,b in zip(measured,("ring_V","jack_ring_V","tip_V")))
        sp.cmd("destroy all")
        assert delta<5e-6,(fault,x,delta)
        tested.append(dict(fault=fault,position=x,netlist_sha256=sha256(text.encode()).hexdigest(),max_node_difference_uV=1e6*delta))
    return tested


def debounce_checks():
    """Model a 1 ms observer. A bad pedal cannot sustain a wet request while its route is armed."""
    records=[]
    for name,initial,events in (
        ("panel_at_heel_insert_toe","panel",((1,"expression"),(3,"panel"),(5,"fault"),(7,"expression"))),
        ("toe_removed_panel_at_heel","expression",((1,"fault"),(4,"panel"),(6,"fault"),(8,"panel"))),
        ("toe_to_false_heel_then_restore","expression",((1,"fault"),(3,"expression")))):
        mode=pending=initial
        consecutive=10
        target=0. if initial=="expression" else 5.
        state=initial
        trace=[]
        for ms in range(121):
            for stamp,value in events:
                if stamp==ms:
                    state=value
            if pending!=state:
                pending,consecutive=state,1
            else:
                consecutive+=1
            if consecutive>=10:
                mode=state
            demand=0. if mode=="expression" and state=="expression" else 5.
            target=demand+(target-demand)*exp(-.001/.047)
            assert 0<=target<=5
            if ms in (0,1,3,5,7,9,12,16,17,20,50,120):
                trace.append(dict(ms=ms,physical=state,debounced=mode,command_V=demand,target_V=target))
        records.append(dict(name=name,events_ms=events,samples=trace))
    return records


def main():
    rows=[nominal(r,x,f) for f in FAULTS for r in (8000,10000,12000) for x in (0,.5,1)]
    sweep=[nominal(r,x/100) for r in (8000,10000,12000) for x in range(101)]
    for r in (8000,10000,12000):
        curve=[v["wet_duty"] for v in sweep if v["pot_ohm"]==r]
        assert curve[0]==0 and curve[-1]==1 and min(np.diff(curve))>=0
    corners=tolerance()
    for r in corners:
        if r["fault"]=="healthy":
            assert r["ring_valid_count"]==r["combinations"]
            if r["electrical_position"] in (0,1):assert r["wet_command_range"]==[r["electrical_position"]]*2
        if r["fault"] in ("open_ring","open_sleeve","short_ring_sleeve","unplugged"):
            assert r["ring_valid_count"]==0
        if r["fault"] in ("open_tip","short_tip_sleeve"):assert r["wet_command_range"]==[0,0]
        if r["fault"]=="short_tip_ring":
            assert all(y in (0,1) for y in r["wet_command_range"])
            if r["electrical_position"]==1:assert r["wet_command_range"]==[1,1]
    states=[]
    for toggle,inserted,knob,x in product(("panel","expression"),(False,True),(0,.5,1),(0,.5,1)):
        wet=nominal(10000,x)["wet_duty"] if toggle=="expression" and inserted else panel(knob)/PERIOD
        states.append(dict(toggle=toggle,inserted=inserted,S_to_SN_closed=not inserted,panel_position=knob,
                           electrical_pedal_position=x,wet_command=wet,existing_reverb_off_wet_factor=0))
    # Size the analog difference gain to put the weakest sampled nominal heel at VREF.
    gain=5/min(r["jack_ring_V"]-r["tip_V"] for r in rows if r["fault"]=="healthy" and r["electrical_position"]==0)
    analog=[]
    for r in (8000,10000,12000):
        curve=[v for v in sweep if v["pot_ohm"]==r]
        values=[min(5,max(0,gain*(v["jack_ring_V"]-v["tip_V"]))) for v in curve]
        analog.append(dict(pot_ohm=r,nominal_dry_command_heel_mid_toe_V=[values[i] for i in (0,50,100)],
                           last_electrical_position_at_dry_clip=max([0]+[i/100 for i,y in enumerate(values) if 5-y<1e-5])))
    source_files=[Path(__file__),MODULE/"results/pedal-interface-observation.json",
                  MODULE/"references/jack-drawing-observation.json",MODULE/"results/settled-bias.json"]
    record=dict(checkpoint="CB-450",complete=True,bench_verified=False,native_adoption=False,
      method="Linear DC nodal solve, resistance/loading reconstruction, quantized control simulation, exact first-order RC solution. Nominal 1%-spaced electrical travel, independent stepped electrical bounds. Mechanical rocking angle and taper are unknown.",
      sources=SOURCE,input_sha256={f.name:sha256(f.read_bytes()).hexdigest() for f in source_files},
      connection={
        "reference":"Shared nominal 5 V VREF from the settled bias candidate is the proposed converter, switching and excitation-buffer supply. Divide 10 k/10 k (0.1% each), buffer with TLV9061; nominal 2.5 V excitation.",
        "ring":"TLV9061 OUT to 1 k (1%) to RINT to TMUX1511 drain D1, S1 to jack R. ADC samples RINT through 1 k. TI gives 4.5 ohm maximum on resistance and 50 nA on leakage under its stated test conditions.",
        "tip":"Jack T to sleeve by 47 k (1%); T to TMUX1511 S2, D2 through 4.7 k (1%) to ADC TIP. S to local control return. T and R are protected S ports; tie SEL1/2 to powered 5 V, tie unused controls low. Cable carries only DC.",
        "toggle":"NMJ6HCD2 SN pulled to shared 5 V through 47 k, S to return. ON–ON toggle common to SELECT digital input with 1 Mohm pull-down; PANEL throw ground, EXP throw SN. Unplugged S–SN closes to ground. Inserted SN opens. High selects expression. T–TN and R–RN unused. SELECT nominal high is 1 Mohm/(1 Mohm+47 k)=0.955 of VDD.",
        "panel":"10 k linear DC panel pot across VREF/ground, 47 k shunt at wiper, 1 k to ADC PANEL. Existing RV602 100 k log wet audio path requires local gain-cell replacement. Pot, taper and travel are assumptions.",
        "mapping":"ATtiny1616 candidate, AIN1/PA1 ring, AIN2/PA2 tip, AIN3/PA3 panel, PC0 digital SELECT, TCA0 WO0/PB0 to output switch. Use 1 k in each ring/panel sense lead. Disable digital input buffers on analog channels, allow ADC acquisition after mux changes, and verify sampling on hardware. VDD-referenced 10-bit ADC, pins within 0..VDD for conversion (absolute normal I/O −0.5..VDD+0.5 V). Ring-valid range 42–47.5% of VDD. Faults that fail the window request dry only in EXP with plug. Wiper/ring fractions <=5% and >=95% select static dry/wet, with continuous endpoint remap using reconstructed arm resistances in between. 1 kHz sample, 10 ms stable select/valid before accepting new route, immediately invalidate bad ring while expression selected. This is proposed logic; the illustrative 1 ms selection simulation covers bounce and fault invalidation. Firmware, acquisition accuracy and EMI are unqualified.",
        "output":"16 MHz / 512 single-slope PWM, 31.25 kHz, hardware timer plus static endpoints. 47 k pull-down on PWM selector; TS5A3159 NC=shared VREF5, NO=ground, COM to 47 k/1 uF low-pass (C to ground) feeding the settled XBI target input. Logic low selects dry. Existing K3 reverb-off shunts the wet output independently. Normalized gain is bounded 0..1; no audio gain, PWM feedthrough or cold release measurement is claimed.",
      },
      bounds={
        "passive":"Hotone Ampero Press 10 k nominal. Sampled 8/10/12 k; added 0–100 ohm to each end of the pot track, 0.1–5 ohm per cable conductor, 0.1/4.5 ohm switch, resistors per stated tolerances. Heel-low and linear travel are hypotheses that require the owner's pedal.",
        "numeric":"VDD 4.75/5.25, excitation divider ratio .4995/.5005 and +/-2 mV buffer offset. +/-1 uA MCU input current engineering bracket plus 50 nA switch leakage. +/-6 LSB ADC conversion uncertainty independently per channel, in addition to rounding. Software window, dead zones and error bands are design trial values, not manufacturer universal guarantees.",
        "source_short_current_max_mA":1000*(5.25*.5005+.002)/990,
        "source_resistor_short_power_max_mW":1000*(5.25*.5005+.002)**2/990,
        "power_off":"Passive pedal cannot supply steady external power. TMUX1511 VDD=0, S=0..3.6 V, D=0 V: maximum magnitude 2 uA per S port, 4 uA arithmetic total for ring+tip, not a regulator-pin measurement. At 25°C and 0..3 V, limit 10 nA per port. Normal excitation peaks at 2.630 V under assumptions. An external 5 V source, negative signal, higher-voltage misplug, supply ramp, hot ESD, floating off rail and jack chassis ground are outside that number. A passive cable with assumed 1 nF per conductor at 2.630 V holds <=3.46 nJ each.",
        "device_limits":"TMUX1511 data sheet pp.4,6: operating supply 1.5..5.5 V, signal 0..min(2*VDD,5.5 V) powered, or 0..3.6 V with VDD<1.5 V; S/D pin absolute −0.5..6 V and ±25 mA. ATtiny1616 standard I/O pin absolute −0.5..VDD+0.5 V. DS40002204A p.505 injection stress values, excluding RESET: ±1 mA for 4.9<VDD≤5.5 V and VPIN<−0.6 V or 5.5<VPIN≤6.1 V; ±15 mA for VDD≤4.9 V under specified pin conditions; ±45 mA total. These are stress limits, not valid conversion or permitted steady backfeed. Ring and tip nominal pins stay within 0..2.5 V, conversion range 0..shared VDD. ADC data sheet pp.513,522 lists typical input leakage <0.05 uA and typical VDD-reference absolute error 2 LSB; no maximum is given for those entries. ±1 uA and ±6 LSB here are engineering screens, not guarantees.",
        "absolute_gain":"The shared reference enforces a continuous normalized 0..1 command under steady supply. The trial does not hold absolute wet gain invariant when that reference moves. With the archived 10 k emitter resistor and full-wet target 0 V, the ideal reference-current scale spans 0.475..0.525 mA over 4.75..5.25 V (0.500 mA at nominal, before real bias errors or resistor tolerance). Absolute gain, rail-ramp order and endpoint residual must be measured with the actual gain cell.",
        "startup":"A cold capacitor at target=0 V initially requests full wet. The existing independent wet mute must cover this interval and supply readiness; verify actual K3 release. With dry PWM default and nominal RC, target reaches 4.9/5 V after 183.9 ms. A reset-only pull-down does not discharge or precharge the smoothing capacitor.",
        "hot_plug":"Only fully seated and fully absent normals are manufacturer established. Partial insertion can momentarily bridge tip/ring or ring/sleeve and change S–SN independently. The 3 ms false-toe waveform is an upper illustrative undebounced request. A stable false toe longer than debounce is indistinguishable from true toe. Ring/sleeve open at the cable and a distant unplug with a cable still seated produce dry. Jack unplug restores panel.",
      },
      nominal=rows,tolerance=corners,selector_states=states,motion=motion(),
      independent_ngspice=spice_check(rows),sampled_selection=debounce_checks(),
      case_counts={"nominal_dc_rows":len(rows),"nominal_healthy_travel_points":len(sweep),
                   "stepped_combinations":sum(z["combinations"] for z in corners),"static_selector_states":len(states)},
      max_sampled_healthy_command_error_fraction=max(abs(y-np.clip((r["electrical_position"]-.05)/.9,0,1)) for r in corners if r["fault"]=="healthy" for y in r["wet_command_range"]),
      analog_comparison={"gain_V_per_V":gain,"nominal":analog,
        "circuit":"An analog alternative buffers ring and tip, subtracts tip from ring and clips the resulting target between zero and VREF. Reduce to about 2.2 V full-scale and scale internally. For jack-normal fallback connect RN to a local 10 k dummy pot-load to ground and TN to the buffered panel-position voltage through an isolation resistor. With no plug the dummy establishes a matched ring and TN supplies the panel tip equivalent. With a plug both normals open. A maintained PANEL/EXP switch separately selects the calibrated panel target or jack path. Physical TN fallback alone cannot detect broken ring/return when a plug remains; gate pedal with a supply-current window and retain common smoothing. No externally driven panel transistor outputs may fight the pedal during partial insertion; isolate the TN drive. Fixed gain equal to 5/minimum nominal heel compresses early travel; actual circuit must allow track-end, resistor and amplifier offsets, ground limiting and off-state protection. This is a numerical baseline; no second circuit has been adopted."},
      decision="Both methods justify a controlled low-voltage bench comparison. The digital candidate gives ratiometric fault discrimination and consistent toe without moving wet audio outside the amplifier, at the cost of a program, protected inputs, a reference load and PWM validation. The fixed-gain difference method removes the converter, firmware and PWM but needs a protected ring-window gate and analog clipping. Both see a tip-to-ring fault as toe whenever the resulting ring load is valid; nearer heel the same short can overload the ring and request dry. Tip-to-sleeve and open tip both request dry. Panel vs optional knob ceiling is policy; this receipt tests the independent expression mode in the current contract. Hardware release and PCB capture need measured pedal direction, normal sequence, controller and startup behavior.")
    target=MODULE/"results/pedal-port-validation.json";temp=target.with_suffix(".partial")
    temp.write_text(json.dumps(record,indent=2,allow_nan=False)+"\n");temp.replace(target)


if __name__=="__main__":
    main()
