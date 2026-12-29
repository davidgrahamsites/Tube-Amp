"""Bound a switched ballast in the 6.3 V heater circuit from measured-in-simulation RMS."""
from itertools import product
import json

from check_main_winding_supply import AMP, WINDINGS

TARGET = (5.67, 6.93)
LOAD = 6.3/(3 + .150 + .0315)
WARM = 1 + .00393*60


def solve(source, rsource, load, wire, ballast, switch):
    series = ballast if switch is None else ballast*switch/(ballast+switch)
    amps = source/(rsource + wire + series + load)
    drop = amps*series
    return dict(socket_V=amps*load, winding_V=source-amps*rsource, current_A=amps,
                ballast_W=drop**2/ballast, switch_pair_W=0 if not switch else drop**2/switch)


def evaluate(fet_ohm, release, insert):
    base = AMP/'simulation'
    d = json.loads((base/'combined-amp-heaters.json').read_text())['rows']
    matched = json.loads((base/'combined-rated-power.json').read_text())['groups']
    full = [r['simulation'] for r in d+[g['rows'][-1] for g in matched]]
    # Normalize the transformer output to the selected mains tap. The full
    # coupled source row retains the rectifier and other secondary burdens.
    w = WINDINGS['372JX']
    records = []
    for r in full:
        nominal = r['mains_V']
        pri = (w.pri1_ohm*w.pri2_ohm/(w.pri1_ohm+w.pri2_ohm) if nominal==120
               else (w.pri1_ohm+w.pri2_ohm)*110/120)
        rsource = WARM*(w.heater_ohm+pri*(w.heater_noload_V/nominal)**2)
        source = r['final']['heater_Vrms']*(1+rsource/LOAD)/r['line_fraction']
        records.append((source,rsource))
    bounds = {}
    def retain(name,d,index):
        if name not in bounds or index*(d['value']-bounds[name]['value'])>0:
            bounds[name] = d
    for (source,rsource),turns,load_scale,wire,ballast,error in product(
            records,(.98,1.02),(.9,1.1),(0,.02),(.22*.95,.22*1.05),(.99,1.01)):
        for pct in range(900,1101):
            voltage = source*turns*pct/1000
            load = LOAD*load_scale
            for state, switch in [('inserted',None),('bypassed',fet_ohm*4),('bypassed_low_R',fet_ohm*2),('short',0.)]:
                values = solve(voltage,rsource,load,wire,ballast,switch)
                sense = values['winding_V']*error
                # Both states are possible in the hysteresis interval.
                allowed = sense>=release if switch is None else sense<=insert
                cond = dict(line_fraction=pct/1000,source_per_unit_V=source,source_ohm=rsource,
                            turns=turns,warm_load_ohm=load,harness_ohm=wire,ballast_ohm=ballast,
                            switch_ohm=switch,sensor_gain=error)
                for quantity,index in [('socket_V',-1),('socket_V',1),('ballast_W',1),('switch_pair_W',1)]:
                    row = dict(value=values[quantity],state=state,conditions=cond)
                    suffix = quantity+('_min' if index<0 else '_max')
                    if allowed and state!='short':
                        retain('normal_'+suffix,row,index)
                    if switch is None or state=='short':
                        retain('stuck_'+state+'_'+suffix,row,index)
    a,b = bounds['normal_socket_V_min']['value'], bounds['normal_socket_V_max']['value']
    return dict(thresholds_winding_V=[release,insert],on_ohm_per_device=fet_ohm,
                warm_target_pass=TARGET[0]<=a<=b<=TARGET[1],source_sensitivities=records,bounds=bounds)


def main():
    base = AMP/'simulation'
    out = dict(checkpoint='CB-250', voltage_target_V=TARGET, hardware_verified=False,
               first=evaluate(.0033,6.43,6.60), revised=evaluate(.00092,6.59,6.74))
    (base/'el34-heater-ballast.json').write_text(json.dumps(out,indent=1)+'\n')


if __name__ == '__main__':
    main()
