"""CB-481. Read the physical center-tap shunt in the unchanged cold-start deck."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack

import numpy as np

import check_parallel_reservoir_start as start
from check_ht_precharge import sp
from check_output_shutdown import rolling
from check_winding_sensor_margin import adc_samples, ADC_FS, RATE, SHUNT, PHASE_SKEW
from check_loaded_trip_response import one_pole

SIM=start.SIM


def fast(waves,n):
    return np.sqrt(np.maximum(0,np.maximum.reduce([rolling(w*w,n) for w in waves])))


def measure(source,series,step,model,params,cal):
    rows={}
    original_sample=start.sample
    def probe(times,t,shunt,heater,voltage,bank,hz):
        ts=np.asarray(sp.vector('time'))
        a,b,tap=[np.interp(t,ts,sp.vector('i(v'+key+')')) for key in ('a','b','t')]
        ct=shunt/SHUNT
        period=round(1/(hz*step))
        true=fast([a,b,tap],period);tag=t[period-1:]
        si=heater>=0
        split=fast([ct*si,ct*~si],period)
        i=int(np.argmax(true))
        interval=slice(i,i+period)
        def rms(w):return float(np.mean(w[interval]**2)**.5)
        rows.update(window_end_s=float(tag[i]),first_full_cycle_s=float(tag[0]),
                    true_window_max_A=float(true[i]), raw_CT_split_max_A=float(max(split)),
                    raw_CT_window_end_s=float(tag[np.argmax(split)]), max_instant_shunt_V=float(max(abs(shunt))),
                    kcl_residual_A=float(max(abs(ct+tap+b))),peak_time_by_section_s=[float(t[np.argmax(abs(w))]) for w in (a,b,tap)],
                    winding_and_CT_RMS_at_true_peak_A={k:rms(w) for k,w in zip(('upper_outer','lower','upper_inner_bias','CT_pos_heater','CT_neg_heater','CT_full'),(a,b,tap,ct*si,ct*~si,ct))},
                    peak_times_and_values=[{'time_s':float(t[np.argmax(abs(w))]),'current_A':float(w[np.argmax(abs(w))])} for w in (a,b,tap)],
                    bank_at_peak_end_V=float(bank[np.argmax(true)+period-1]),monitor_cases=[])
        assert rows['kcl_residual_A']<1e-6
        adc_delta=(cal['offset_target_V']+ADC_FS/(2*(2**23-1)))/SHUNT
        # ADC and continuous protection are replayed from the first full window;
        # the slow mean-square estimate starts cold at zero switch-on energy.
        for phase,(stamp,out,ht) in enumerate(adc_samples(t,shunt,heater/12)):
            current=np.abs(out/SHUNT)
            assert max(abs(out))<ADC_FS
            for skew in (-PHASE_SKEW,0.,PHASE_SKEW):
                pos=np.interp(stamp-skew,stamp,ht)>=0
                rec={'phase':phase,'heater_skew_us':int(round(1e6*skew))}
                for label,gain,offset in (('low',1-cal['gain_target'],-adc_delta),('high',1+cal['gain_target'],adc_delta)):
                    x=np.maximum(0,current*gain+offset)
                    r=fast((x*pos,x*~pos),round(RATE/hz))
                    rt=stamp[round(RATE/hz)-1:]
                    hits=np.flatnonzero(r>=.450)
                    slow=np.sqrt(np.maximum(0,np.maximum(one_pole((x*pos)**2,1/RATE,1.,0.),one_pole((x*~pos)**2,1/RATE,1.,0.))))
                    rec[label]=dict(peak_A=float(max(r)),peak_at_s=float(rt[np.argmax(r)]),
                                    first_at_450_s=float(rt[hits[0]]) if len(hits) else None,
                                    last_at_450_s=float(rt[hits[-1]]) if len(hits) else None,
                                    max_cold_slow_A=float(max(slow)),fast_max_before_preamp_request_A=float(max(r[rt<start.REQUEST])))
                rows['monitor_cases'].append(rec)
        return original_sample(times,t,shunt,heater,voltage,bank,hz)
    # Allow the original trial to return its normal charge-window and preamp
    # decisions. Read saved branch vectors while its own solved deck is active.
    direct_series_control=series and abs(step-.0001)<1e-12
    with ExitStack() as stack:
        stack.enter_context(patch.object(start,'sample',probe))
        if series and not direct_series_control:
            original_route=start.configure
            def original_bank(deck,**options):
                options['series']=True
                options['leakage']=False
                return original_route(deck,**options)
            stack.enter_context(patch.object(start,'configure',original_bank))
        basic=start.trial((source,model,params,direct_series_control,not series,step))
    assert abs(basic['max_cycle_winding_A']-rows['true_window_max_A'])<1e-9
    return dict(series_control=series,max_step_s=step,charge_conditions_passed=basic['permitted'],dwell_margin_s=basic['dwell_margin_s'],**rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('us1m',type=Path)
    model=start.read_model(parser.parse_args().us1m)
    manifest=json.loads((SIM/'parallel-reservoir-start.json').read_text())
    prev=json.loads(start.REFERENCE.read_text())
    cal=json.loads((SIM/'winding-calibration.json').read_text())
    target=next(r['result'] for r in manifest['refined'] if r['result']['mains_V']==132)
    source=next(r for r in prev['rows'] if r['mains_V']==target['mains_V'] and target['phase_deg']==r['phase_deg']
                and target['heater_fraction']==r['heater_resistance_fraction'] and target['corner']==r['paired_corner'])
    rows=[]
    # Make the new matching series control directly from the published CB358
    # inputs. The trial's built-in 100 us source comparison is only valid at
    # that original sample step; use the equivalent unmodified series run there.
    for series,step in ((False,25e-6),(True,100e-6),(True,25e-6)):
        row=measure(source,series,step,model,prev['params'],cal)
        print(series,step,row['window_end_s'],row['true_window_max_A'],row['raw_CT_split_max_A'],row['monitor_cases'][0],flush=True)
        rows.append(row)
    assert abs(rows[0]['true_window_max_A']-target['max_cycle_winding_A'])<2e-6
    files=[Path(__file__),Path(start.__file__),SIM/'parallel-reservoir-start.json',SIM/'winding-calibration.json',start.REFERENCE]
    (SIM/'parallel-bank-ct.json').write_text(json.dumps(dict(checkpoint='CB-481',hardware_verified=False,
        scope='132 V, 60 Hz, 0 degree cold start only. Both charge stages commanded as before; overload replay observes shunt with no imposed interruption. Monitor cold and ready starting at t=0 assumed for protection replay.',
        input_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in files},
        stage_mark_times_s=start.TIMES,preamp_request_s=start.REQUEST,published_fine_peak_A=target['max_cycle_winding_A'],rows=rows),indent=1,allow_nan=False)+'\n')
if __name__=='__main__':
    main()
