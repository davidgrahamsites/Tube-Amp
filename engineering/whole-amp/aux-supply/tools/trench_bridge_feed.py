"""CB-141 dual-anode bridge and tighter feed tolerance on the 100 VA winding trial."""
from concurrent.futures import ProcessPoolExecutor
import json
from unittest.mock import patch

import guard_transformer
import schottky_bridge
from bank_start_surge import calculate as surge_case
from reservoir_delivery import ACTUAL, RESULTS, rectifier_jobs, test_case, sink_junctions

# ST Table 3 applies when both anodes are externally connected. The cold
# and low-drop curves remain explicitly imposed sensitivities.
CURVES = {'25C_max_points':(.605,.715), '125C_max_points':(.530,.625),
          'cold_extra_150mV':(.755,.865), 'light_drop_sensitivity':(.40,.49)}


def test(args, *, bridge_arms=None, charge_common=(0.,0.), feed_options=None,
         positive_raw_iq_A=0., series_loss_ohm=0., u4_sink_K_W=2.10, shared_sink_K_W=3.10):
    job, copper_c, charge, delivery = args
    case, mode, profile, curve, *rest = job
    part = guard_transformer.TRANSFORMERS[1]
    old_fit = schottky_bridge.model
    old_winding = guard_transformer.surrogate
    def winding(*args):
        w=old_winding(*args)
        w['series_ohm_per_half'] *= 1+.00393*(copper_c-25)
        return w
    # The previous heavy cases already charged each rail for two old diode
    # leakages. Raise that branch load to the new upper leakage values.
    extra=2*(.0135-.0045 if curve=='125C_max_points' else .000026-.0000035) if case['heavy'] else 0
    case=dict(case, charger_input_A_each=case['charger_input_A_each']+extra+positive_raw_iq_A,
              negative_charger_A=case['negative_charger_A']+extra)
    stress=case['leakage_case']!='warm'
    config=('KEMET',charge,delivery,.18 if stress else .012,.018 if stress else .006)
    with patch.object(guard_transformer,'TRANSFORMERS',[part]),patch.object(guard_transformer,'surrogate',winding),patch.object(schottky_bridge,'model',lambda *unused:old_fit(*CURVES[curve])):
        row=test_case(((case,mode,profile,curve,*rest),config),include_feed_inputs=True,
                      bridge_arms=bridge_arms,charge_common=charge_common)
    midpoint=json.loads(ACTUAL.read_text())
    trace=.01724*(1+.00393*80)*midpoint['feed_pair_length_mm']/(70*midpoint['feed_pair_width_mm'])
    result={}
    for resistance, installed_tolerance in (feed_options or [(r, .04) for r in (8.2, 8.24, 8.4, 8.6)]):
        points=[]
        for feed in row['feed_inputs']:
            i4=feed['U4_input_A']
            watts=feed['base_watts'].copy()
            # Base U4 device heat used 7.2 ohms and the original low tolerance.
            watts['U4']-=i4*i4*(resistance*(1-installed_tolerance)-7.2*(1-feed['tolerance']))
            temps=sink_junctions(watts,70,u4_sink_K_W,shared_sink_K_W,1,.5)
            for ref in ('U4','U7'):
                temps[ref]-=.25*watts[ref]
            points.append((row['board_positive_min_V']-i4*(resistance*(1+installed_tolerance)+trace+series_loss_ohm),temps,
                           i4*i4*resistance*(1+installed_tolerance)))
        result[str(resistance)]=dict(U4_min_V=min(p[0] for p in points),
                                     junction_C={ref:max(p[1][ref] for p in points) for ref in temps},
                                     feed_pair_max_W=max(p[2] for p in points))
    row.pop('feed_inputs')
    return dict(row,feed_trials=result)


def main():
    scenarios=[]
    jobs=rectifier_jobs()
    with ProcessPoolExecutor(max_workers=3) as pool:
        for copper_c,charge,delivery in [(25,.001,.001),(25,.010,.015),(75,.010,.015)]:
            rows=list(pool.map(test,[(j,copper_c,charge,delivery) for j in jobs]))
            voltages={key:(min if 'min' in key else max)(r[key] for r in rows) for key in
                      ('board_positive_min_V','board_negative_min_V','board_positive_max_V','board_negative_max_V')}
            feeds={}
            for key in rows[0]['feed_trials']:
                values=[r['feed_trials'][key] for r in rows]
                feeds[key]=dict(U4_min_V=min(v['U4_min_V'] for v in values),
                                max_junction_C=max(max(v['junction_C'].values()) for v in values),
                                pair_max_W=max(v['feed_pair_max_W'] for v in values))
            scenarios.append(dict(winding_C=copper_c,charging_ohm_each=charge,delivery_ohm_each=delivery,
                                  board_rails_V=voltages,feeds=feeds,rows=rows))
            print(copper_c,charge,voltages,feeds,flush=True)
    # Only the lower-drop curve is used for the high current inrush.
    from itertools import product
    import bank_start_surge
    with patch.object(bank_start_surge,'model',lambda a,b:schottky_bridge.model(*CURVES['light_drop_sensitivity'])):
        surge=[surge_case((1,mode,.75,phase,.001,.001,2e-6))
               for mode,phase in product(((132,115,60),(242,230,50)),range(0,181,15))]
    report=dict(checkpoint='CB-141',mpn='STPST10H100SB-TR',source='https://www.st.com/resource/en/datasheet/stpst10h100sb.pdf',
                status='Circuit trial. Both anodes must be shorted externally. Uses prior bridge copper surrogate, no new dual-anode board path or mounting qualification. Feed budget ±4% assumed for total installed resistance. Light-load rows retain zero imposed leakage for the high-rail screen. Diode loss is forward model only; imposed reverse leakage needs an independent heat allowance.',
                curves_at_5A_and_10A_V=CURVES,scenarios=scenarios,surge=surge)
    (RESULTS/'trench-bridge-feed.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
