"""Compare the actual ADC filter and bounded sensor errors with each HT winding waveform."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from check_loaded_screen_supply import SIM, amp, read_model
from check_loaded_trip_response import SENSE, STEP, attach, cases, one_pole
from check_output_shutdown import evaluate, rolling

RATE = 32000
OSR = 128
SHUNT = .100
GAIN_ERROR = .025
OFFSET_V = .000200
THERMAL_A = .268
RATING_A = .288
FAST_A = .450
PHASE_SKEW = .000250
ADC_FS = .300


def adc_samples(t, current_V, heater_V):
    # Two 100-ohm input resistors and 4.7 nF differential. The input resistance
    # is a sensitivity value. Resolve the RC exactly for each linear SPICE segment.
    source_R, input_R = 200., 300000.
    current_V = current_V * input_R / (input_R + source_R)
    tau = 4.7e-9 * source_R * input_R / (input_R + source_R)
    dt = t[1] - t[0]
    decay = np.exp(-dt/tau)
    steps = np.diff(current_V, append=current_V[-1])
    memory = decay**np.arange(1 + int(np.ceil(-np.log(1e-14)*tau/dt)))
    lag = np.r_[0., -(tau/dt)*(1-decay)*np.convolve(steps[:-1],memory)[:len(t)-1]]
    slope = steps/dt

    # Three 128-clock boxcars at 4.096 MHz. Compute only the two output phases
    # required; limit temporary memory independently of capture length.
    taps = np.ones(OSR)/OSR
    kernel = np.convolve(np.convolve(taps,taps),taps)
    history = len(kernel)-1
    count = int(np.floor(t[-1]*RATE))
    output = np.empty((2,2,count))
    for start in range(0,count,1024):
        end = min(start+1024,count)
        clock = np.arange(start*OSR-history,end*OSR)/(RATE*OSR)
        instant = np.maximum(0,clock)
        index = np.minimum((instant/dt).astype(int),len(t)-1)
        frac = instant-t[index]
        alpha = np.exp(-frac/tau)
        raw = current_V[index] + slope[index]*(frac-tau*(1-alpha)) + lag[index]*alpha
        heater = np.interp(clock,t,heater_V)
        for channel, wave in enumerate((raw,heater)):
            blocks = np.lib.stride_tricks.sliding_window_view(wave,len(kernel))
            for phase, offset in enumerate((0,OSR//2)):
                output[phase,channel,start:end] = np.einsum('ij,j->i',blocks[offset::OSR],kernel)
    for phase in range(2):
        times = (np.arange(count)+phase*.5)/RATE
        yield times,output[phase,0],output[phase,1]


def detectors(waves, times, hz, extended):
    step = times[1]-times[0]
    start = round(.300/step)
    block = round(.100/step)
    cycle = round(1/(hz*step))
    fast,slow = [],[]
    for wave in waves:
        square = wave**2
        fast.append(rolling(square,cycle))
        initial = float(np.mean(square[start-block:start]))
        history = one_pole(square[start:],step,1.,initial)
        if extended:
            # For a steady block the filter state is unchanged after one period.
            # Solve for that starting state and append its periodic last 100 ms.
            last = square[-block:]
            initial = one_pole(last,step,1.,0.)[-1]/(-np.expm1(-block*step))
            history = np.r_[history,one_pole(last,step,1.,initial)]
        slow.append(history)
    return (times[cycle-1:],np.sqrt(np.maximum(0,np.maximum.reduce(fast))),
            times[start:],np.sqrt(np.maximum(0,np.maximum.reduce(slow))))


def capture(deck, end, params, *, threshold_trials=(), speaker_check=False, require_power_match=False,
            measured_output_tap=None):
    keys = SENSE[:5]+(('v(speaker)',) if speaker_check else ())
    if measured_output_tap is not None:
        assert speaker_check and measured_output_tap in (4,8,16)
        keys += ('v(ot_4)','i(vload_sense)')
    sp = amp.sp
    sp.load(deck)
    sp.cmd('option itl4=300')
    sp.cmd('save '+' '.join(keys))
    max_step=min(STEP,1/(256*1000)) if speaker_check else STEP
    sp.cmd(f'tran {max_step} {end} 0 {max_step}')
    t = np.asarray(sp.vector('time'))
    if len(t)<2 or t[-1]<end-1e-8:
        raise ValueError(f'Incomplete transient at {t[-1] if len(t) else 0.:.7f} s')
    grid = np.arange(round(end/STEP)+1)*STEP
    waves = [np.interp(grid,t,sp.vector(k)) for k in keys[:5]]
    audio = {}
    if speaker_check:
        # Same 100 ms Hann-free coherent window as the clean-power criterion.
        sample_times=end+(np.arange(25600)/256-100)*.001
        speaker=np.interp(sample_times,t,sp.vector(keys[5]))
        harmonic_Vpk=2*abs(np.fft.rfft(speaker)[np.arange(1,11)*100])/len(speaker)
        load_ohm = measured_output_tap if measured_output_tap is not None else 8
        audio=dict(power_W=float(harmonic_Vpk[0]**2/(2*load_ohm)),
                   distortion_pct=float(100*np.linalg.norm(harmonic_Vpk[1:])/harmonic_Vpk[0]))
        if measured_output_tap is not None:
            current = np.interp(sample_times,t,sp.vector('i(vload_sense)'))
            feedback = np.interp(sample_times,t,sp.vector('v(ot_4)'))
            def fundamental(wave):
                return 2*np.fft.rfft(wave)[100]/len(wave)
            voltage, amperes, sense = map(fundamental,(speaker,current,feedback))
            assert abs(voltage/amperes-load_ohm)<1e-5
            fundamental_power = float(.5*(voltage*amperes.conjugate()).real)
            assert abs(fundamental_power-audio['power_W'])<1e-5
            audio.update(speaker_Vpk=abs(voltage),load_Apk=abs(amperes),fixed_tap_Vpk=abs(sense),
                         feedback_to_load_ratio=abs(sense/voltage),real_fundamental_W=fundamental_power,
                         total_real_W=float(np.mean(speaker*current)))
    sp.cmd('destroy all')
    if any(not np.isfinite(w).all() for w in waves):
        raise ValueError('Nonfinite winding or sensor voltage')
    if require_power_match and abs(audio['power_W']-25.)>.025:
        return dict(speaker=audio,needs_power_match=True)
    hz = 60 if params['selector_V']==120 else 50
    extended = params['name']=='rated'
    _,_,slow_t,true_slow = detectors(waves[:3],grid,hz,extended)
    # Interpolate to the same instants. Align the optional steady block to the
    # source clock rather than bridging a transient-to-asymptotic discontinuity.
    source_count = len(slow_t)
    rows = []
    for phase,(times,ct,heater) in enumerate(adc_samples(grid,waves[3],waves[4]/12)):
        # Magnitude bounds hold for either polarity, even if offset always
        # opposes the signal. Half a count allows output rounding.
        offset_A = (OFFSET_V+ADC_FS/(2*(2**23-1)))/SHUNT
        current = abs(ct)/SHUNT
        low = np.maximum(0,current*(1-GAIN_ERROR)-offset_A)
        high = current*(1+GAIN_ERROR)+offset_A
        for skew in (-PHASE_SKEW,0.,PHASE_SKEW):
            sign = np.interp(times-skew,times,heater)>=0
            bounds = []
            for sense in (low,high):
                bounds.append(detectors((sense*sign,sense*~sign),times,hz,extended))
            fast_t,fast_low,actual_t,slow_low = bounds[0]
            _,fast_high,_,slow_high = bounds[1]
            truth = np.interp(actual_t,slow_t,true_slow[:source_count])
            if extended:
                count = round(.100*RATE)
                extra_t = times[-count:]
                last_t = grid[-(len(true_slow)-source_count):]
                truth = np.r_[truth,np.interp(extra_t,last_t,true_slow[source_count:])]
            near = (truth>=.248)&(truth<=.300)
            at_rating = truth>=RATING_A
            crossed = np.flatnonzero(slow_low[:len(actual_t)]>=THERMAL_A)
            first_rated = np.flatnonzero(at_rating[:len(actual_t)])
            fast_crossed = np.flatnonzero(fast_low>=FAST_A)
            rows.append(dict(clock_phase=phase,heater_skew_us=round(skew*1e6),
                slow_high_peak_A=float(slow_high.max()),fast_high_peak_A=float(fast_high.max()),
                largest_near_limit_underread_A=float(max(0,np.max(truth[near]-slow_low[near]))) if near.any() else None,
                least_reading_when_true_at_or_above_rating_A=float(np.min(slow_low[at_rating])) if at_rating.any() else None,
                first_late_slow_trip_s=float(actual_t[crossed[0]]) if len(crossed) else None,
                first_true_slow_rating_s=float(actual_t[first_rated[0]]) if len(first_rated) else None,
                first_late_fast_trip_s=float(fast_t[fast_crossed[0]]) if len(fast_crossed) else None))
            if threshold_trials:
                trials={}
                for value in threshold_trials:
                    indices=np.flatnonzero(slow_low[:len(actual_t)]>=value)
                    trials[str(value)]=float(actual_t[indices[0]]) if len(indices) else None
                rows[-1]['latest_slow_crossing_s_by_threshold_A']=trials
    peak = float(np.max(abs(waves[3]))*(1+GAIN_ERROR)+OFFSET_V)
    result=dict(hz=hz,steady_block_checked=extended,ct_worst_input_peak_V=peak,
                heater_input_peak_V=float(np.max(abs(waves[4]))/12),results=rows)
    if speaker_check:
        result['speaker']=audio
    return result


def solve(params,models,xml,diode):
    job=(models[:2],xml,models[2],params['name'],params['selector_V'],params['line'],
         params['drive_mVpk'],params['short_B'],None)
    row=evaluate(job,duration=params['end_s'],screen_resistance=1800,
                 extra_network=partial(attach,params=params,diode=diode),
                 probe=partial(capture,params=params))
    print(params['name'],params['selector_V'],'trace' in row,row.get('unresolved',''),flush=True)
    return row


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for part in ('sic','us1g','bav','us1m'):
        parser.add_argument(part)
    args=parser.parse_args()
    with TemporaryDirectory() as tmp,ProcessPoolExecutor(max_workers=4) as pool:
        xml=str(Path(tmp)/'amp.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        run=partial(solve,models=(args.sic,args.us1g,args.bav),xml=xml,diode=read_model(args.us1m))
        rows=list(pool.map(run,cases()))
    (SIM/'winding-sensor-margin.json').write_text(json.dumps(dict(checkpoint='CB-319',hardware_verified=False,
        adc='ADS131M04',input_gain=4,output_rate_Hz=RATE,oversampling_ratio=OSR,shunt_ohm=SHUNT,
        acceptance_gain_error=GAIN_ERROR,acceptance_offset_V=OFFSET_V,thermal_limit_A=THERMAL_A,
        transformer_rating_A=RATING_A,fast_limit_A=FAST_A,rows=rows),indent=1,allow_nan=False)+'\n')
