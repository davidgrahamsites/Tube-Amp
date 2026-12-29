"""Compare J4 pass-short behavior. Keep these parts out of the order and the 5 V logic rail."""
from pathlib import Path
from itertools import product
from hashlib import sha256
import json

E=Path(__file__).resolve().parents[1]/'evidence'
FIRST=E/'jack-power.json'
RATES=json.loads(FIRST.read_text())
RAW=(16.,27.)
CONTROL=(3.135,3.465)
LED_V=(4.35,5.25)
RS=(297.,363.)
A=.012


def loads():
    old=RATES['current']
    assert old['budget_A']==A and old['shorted_pass_LED_A']>.030
    groups=[]
    for nominal,tol in ((620,.01),(560,.03),(536,.02),(510,.02)):
        demand=old['terms'].copy()
        demand['led_A']=LED_V[1]/(nominal*(1.-tol))
        # Change from 10 to 15 kilohms for the gate. Include a 100k gate return
        # and a second 100k bias on the independent MUTE command.
        demand['gate_charge_A']=CONTROL[1]/14850.
        demand['command_pull_A']=CONTROL[1]/99000.
        total=sum(demand.values())
        low=(LED_V[0]-1.50-.050)/(nominal*(1.+tol))
        groups.append(dict(nominal=nominal,tolerance=tol,terms=demand,total_A=total,
           led_low_A=low,led_high_A=demand['led_A'],error_allowance_V=LED_V[0]-1.55-.005*nominal*(1.+tol),
           resistor_W=LED_V[1]*demand['led_A'],spare_A=A-total,fits=low>=.005 and total<=A))
    assert [g['nominal'] for g in groups if g['fits']]==[536]
    # Keep the assumed source minimum separate from the loaded gate. Charge current is limited
    # by the series resistor. The gate leakage assumption applies only after settling.
    gate=(3.035-15150.*1.e-6)*99000./(99000.+15150.)
    assert gate>2.5
    return dict(alternatives=groups,gate_min_V=gate,chosen=groups[2],
        drop_limit_50mV_ohm=.05/groups[2]['led_high_A'],assumed_after_start_A=A)


def series():
    rows=[]
    # Two separate 5 V regulator positions. Use a provisional loss law only
    # while the second device runs without its full regulation margin.
    for raw,a,b,mode,x,y,loss in product(RAW,RS,RS,('healthy','first short','second short'),
                                         (4.9,5.1),(4.9,5.1),(.06,.50)):
        vin=raw-(a+b)*A
        assert vin>5.5
        intermediate=vin if mode=='first short' else x
        v=intermediate if mode=='second short' else min(y,intermediate-loss)
        reserve=v-.05-LED_V[0]
        assert reserve>=-1.e-12 and v+.15<=LED_V[1]+1.e-12
        rows.append(dict(raw_V=raw,r1=a,r2=b,mode=mode,first_set_V=x,second_set_V=y,loss_V=loss,
           first_input_V=vin,intermediate_V=intermediate,second_output_V=v,
           one_live_stage_with_regulation_headroom=mode!='healthy',voltage_margin_after_50mV_V=reserve))
    # The drop before a regulator is not protection for the second regulator or its input
    # capacitor. Take the no-current limit when one pass element has shorted.
    assert len(rows)==192 and abs(min(q['second_output_V'] for q in rows)-4.4)<1.e-10
    old=RATES['current']
    old_amps=(27.-1.60)/(560*1.03+2*RS[1])
    old_v=27.-.001*(2*RS[0])
    power=RAW[1]**2/(4.*RS[0])
    return dict(rows=rows,margin_min_V=min(r['voltage_margin_after_50mV_V'] for r in rows),
        input_min_V=min(r['first_input_V'] for r in rows),output_range_V=[min(r['second_output_V'] for r in rows),max(r['second_output_V'] for r in rows)],
        max_no_load_intermediate_V=27.,pass_short_without_series_A=old['shorted_pass_LED_A'],
        short_with_series_example_A=old_amps,short_with_series_1mA_example_V=old_v,
        upstream_initial_A=27./sum([RS[0]]*2),upstream_worst_each_W=power,
        initial_hard_short_vs_budget=27./(2*RS[0]*A),normal_each_W=A*A*RS[-1],
        # Assume 10 uF for each sensitive node at the voltage stated. No capacitor selected.
        local_mJ_per_10uF=[dict(v=v,energy=.005*v*v) for v in (27.,5.25,3.465)],
        hold_fault='A raw-side short, storage discharge, startup, reverse current and 3.3 V pass short remain outside the static model.')


def commands():
    # After contact permission ends, two independently proved shunts and shutdown must persist.
    # This is a sequence contract. It assumes external confirmations, not a working controller.
    rows=[]
    for valid,bridge,shutdown,shunts,play,permit in product((False,True),repeat=6):
        eligible=valid and bridge
        requested=eligible and not shutdown and play and permit
        # Select low voltage at MUTE only for playback or a verified shutdown.
        clear=valid and ((shutdown and shunts) or requested)
        state='blocked' if not eligible and not (valid and shutdown and shunts) else (
            'drain' if shutdown and shunts else 'play request' if requested else 'mute')
        if state=='drain':assert clear and shunts and shutdown
        if not valid:assert state=='blocked'
        if requested:assert bridge and valid and permit and not shutdown
        # A blocked row carries no electrical output guarantee.
        rows.append(dict(control_good=valid,bridge_good=bridge,shutdown_proved=shutdown,
            shunts_proved=shunts,play_request=play,permission=permit,mode=state,
            switch_high=clear if state!='blocked' else None))
    assert len(rows)==64
    return rows


def main():
    summary=dict(hardware_verified=False,release=False,order_quantity=0,loads=loads(),
        series=series(),commands=commands(),hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),FIRST)},
        scope='Two TPS7A1650DGNR trials from the positive raw bank. Treat separate pass shorts as steady resistive faults. Use a 60 to 500 mV imposed loss for a lightly loaded second device in dropout. The data sheet does not guarantee the 12 mA transfer. Require a measured 4.35 to 5.25 V branch, including regulation and wiring. The branch draw estimate includes assumed quiescent and logic budgets. No fault current or pulse survival approval.')
    (E/'jack-supply.json').write_text(json.dumps(summary,indent=1,allow_nan=False)+'\n')
    print(summary['loads'])
    print({k:v for k,v in summary['series'].items() if k!='rows'})


if __name__=='__main__':main()
