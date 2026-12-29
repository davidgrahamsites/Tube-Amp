"""Find a fixed transformer threshold between measured model envelopes at both settings."""
from hashlib import sha256
import json

from check_winding_sensor_margin import FAST_A, RATING_A, SIM


def main():
    inputs=('preamp-winding-rated.json','preamp-winding-overload.json','winding-sensor-margin.json','primary-clamp-delay.json')
    rated,overload,previous,operating=[json.loads((SIM/path).read_text()) for path in inputs]
    delays={r['selector_V']:r['assumed_delay_s'] for r in operating['rows']}
    assert len(rated['rows'])==8 and len(overload['rows'])==13 and len(previous['rows'])==15
    cases=rated['rows']+overload['rows']
    assert all('results' in r.get('trace',{}) and len(r['trace']['results'])==6 for r in cases)
    assert all(abs(r['trace']['speaker']['power_W']-25)<=.025 for r in rated['rows'])
    healthy=[r for r in cases if r['params']['name'] in ('rated','strum','six_notes')]
    input_peaks={name:max(r['trace'][name] for r in cases)
                 for name in ('ct_worst_input_peak_V','heater_input_peak_V')}
    within_converter=input_peaks['ct_worst_input_peak_V']<.300 and input_peaks['heater_input_peak_V']<1.200
    normal_high=max(t['slow_high_peak_A'] for r in healthy for t in r['trace']['results'])
    fast_high=max(t['fast_high_peak_A'] for r in healthy for t in r['trace']['results'])
    evidence=[t for r in cases+previous['rows'] for t in r['trace']['results']]
    rating_read=min(t['least_reading_when_true_at_or_above_rating_A'] for t in evidence
                    if t['least_reading_when_true_at_or_above_rating_A'] is not None)
    under=max(t['largest_near_limit_underread_A'] or 0 for t in evidence)
    ceiling=min(rating_read,RATING_A-under)
    trials=[]
    for threshold in rated['thresholds_A']:
        timing=[]
        for row in overload['rows']:
            p=row['params']
            for t in row['trace']['results']:
                at_rating=t['first_true_slow_rating_s']
                if at_rating is None:
                    continue
                slow=t['latest_slow_crossing_s_by_threshold_A'][str(threshold)]
                fast=t['first_late_fast_trip_s']
                cut=min((c for c in (slow,fast) if c is not None),default=None)
                timing.append(dict(case=p['name'],selector_V=p['selector_V'],sample_phase=t['clock_phase'],
                    heater_skew_us=t['heater_skew_us'],first_true_rating_s=at_rating,
                    latest_detector_s=cut,cut_margin_s=at_rating-cut-delays[p['selector_V']] if cut is not None else None))
        assert timing
        limiting=min(timing,key=lambda t:t['cut_margin_s'] if t['cut_margin_s'] is not None else -1)
        headroom=min(threshold-normal_high,ceiling-threshold)
        passed=(within_converter and headroom>0 and fast_high<FAST_A and
                limiting['cut_margin_s'] is not None and limiting['cut_margin_s']>0)
        trials.append(dict(threshold_A=threshold,healthy_margin_A=threshold-normal_high,
            protection_margin_A=ceiling-threshold,smaller_current_margin_A=headroom,
            tightest_timing=limiting,passes=passed))
    allowed=[r for r in trials if r['passes']]
    selected=max(allowed,key=lambda r:r['smaller_current_margin_A']) if allowed else None
    report=dict(checkpoint='CB-346',hardware_verified=False,highest_healthy_A=normal_high,
        highest_healthy_fast_A=fast_high,minimum_indicated_at_rating_A=rating_read,
        maximum_near_rating_underread_A=under,conservative_ceiling_A=ceiling,
        converter_peaks=input_peaks,within_converter_range=within_converter,
        documented_release_delay_s=delays,candidates=trials,selected_threshold_A=selected['threshold_A'] if selected else None,
        inputs_sha256={p:sha256((SIM/p).read_bytes()).hexdigest() for p in inputs},
        scope='Select the tested threshold with the greatest smaller current margin, among those which '
              'also clear before the one-second winding estimate reaches its rating in the new fault replays. '
              'Take the earlier guaranteed fast or slow command for each trace, then allow CB-294 mechanical '
              'and arc delay. The current-error ceiling also includes earlier CB-319 waveforms. Verify '
              'converter error, contactor clearing and actual winding temperature on the prototype.')
    (SIM/'preamp-winding-threshold.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
