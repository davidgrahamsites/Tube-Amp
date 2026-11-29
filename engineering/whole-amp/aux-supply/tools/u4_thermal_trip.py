"""Screen U4 temperature sensing and measure shutdown into a persistent short."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json

from split_regulator_sinks import evaluate, MODULE
from u4_current_limit import branches, circuit, measures, MODEL


def thermal_budget():
    split = json.loads((MODULE/'results/split-regulator-sinks.json').read_text())['rows']
    faults = json.loads((MODULE/'results/u4-current-limit.json').read_text())['rows']
    budgets = []
    for case in branches():
        selected = [r for r in faults if r['case'] == case and r['pin1_ohm'] == 1800]
        short_watts = max(r['fault_W'] for r in selected)
        # Retain maximum adjacent-sink load to screen transfer during a fault.
        adjacent = max(split, key=lambda r:r['secondary_W'])
        watts = dict(adjacent['watts'], U4=short_watts)
        coupled = evaluate(watts, 70, 2.5, 4.5, 1, .5)['U4']
        uncoupled = evaluate(watts, 70, 2.5, 4.5, 1, 0)['U4']
        budgets.append(dict(source=case, constant_power_W=short_watts,
                            without_transfer_C=uncoupled, with_transfer_C=coupled,
                            transfer_from_W=adjacent['secondary_W']))
    return budgets


def thresholds():
    temperatures = []
    for ref, top, bottom, bias, error in product((.8*.991,.8*1.009), (.999,1.001), (.999,1.001),
                                                (-200e-9,200e-9), (-.1,.1)):
        rt, rb = 5.11e3*top, 12.7e3*bottom
        sensor = ref*(1+rt/rb) + bias*rt
        temperatures.append(dict(ref_V=ref, top_ohm=rt, bottom_ohm=rb, bias_A=bias,
                                 sensor_error_V=error, temp_pin_V=sensor,
                                 load_uA=(sensor-ref)/rt*1e6, crossing_C=(sensor-error)/.01))
    return temperatures


def shutdown(job):
    name, corner, ambient, cap, control = job
    deck = circuit(MODEL, corner, ambient, 1800, cap)
    deck = deck.replace('inp 0 inp temp','inp 0 enable temp')
    deck = deck.replace('4m 1 4.01m 0','9.3m 1')
    # The control is imposed. The transistor transfers the regulator shutdown
    # command. These three cases cannot demonstrate how a supervisor generates it.
    waveform = {'hold':'3.99m 0 4m 1', 'retry':'3.99m 0 4m 1 6.99m 1 7m 0',
                'never':'9.3m 0'}[control]
    deck += f'''Vcmd cmd 0 PWL(0 0 {waveform})
Rpull raw enable 11k
Bpull enable 0 I=V(cmd)*max(0,(V(enable)-.350)/1)
'''
    watts='(V(inp)*I(Vin)-V(out)*I(Vout)+V(set)*I(Rset)-V(ilim)*I(Vsense))'
    expr={'enabled_v':('V(res)','1.5m','1.9m'),'fault_w':(watts,'3m','3.9m'),
          'hold_w':(watts,'5m','6m'),'end_w':(watts,'8m','9m'),
          'hold_input_a':('I(Vin)','5m','6m'),'enable_v':('V(enable)','5m','6m'),
          'end_out_a':('I(Vout)','8m','9m')}
    for label,(quantity,start,stop) in expr.items():
        deck += f'.meas tran {label} AVG {quantity} FROM={start} TO={stop}\n'
    return dict(source=name,ambient_C=ambient,cap_uF=cap,control=control,
                deck_sha256=sha256(deck.encode()).hexdigest(),**measures(deck,expr))


def main():
    corners=branches()
    jobs=[(name,corners[name],temp,cap,control) for name,temp,cap,control in
          product(corners,(25,70),(10,22),('hold','retry','never'))]
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(shutdown,jobs))
    data=dict(sensor='TPS3762D02OVDDFR thresholds; LT3086 TEMP loaded error ±100 mV sensitivity',
              thermal=thermal_budget(),thresholds=thresholds(),shutdown=rows,
              model_sha256=sha256(MODEL.read_bytes()).hexdigest())
    (MODULE/'results/u4-thermal-trip.json').write_text(json.dumps(data,indent=1)+'\n')


if __name__=='__main__':
    main()
