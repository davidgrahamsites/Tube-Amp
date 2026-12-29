"""Write one T05 ripple record, or verify it offline without opening any simulator."""
import sys
from inputs import inputs, close
from sample import D, FREQ, ORDERS, save, read
from trials import controls, matched, audio_trial, spreads
from network import RAIL, EDGE, LMAG, TURNS


def current_stamp(screen):
    # The idle measurement already includes the active channel. Preserve the existing budget.
    budget = screen['values']['budget']
    actual, = [q for q in budget['scenarios'] if q['rail_V']==RAIL and not q['right_enabled']
               and q['unmodeled_W']==0.]
    assert actual['pvcc_A']==.019 and actual['analog_and_protection_A']==.005
    peak = max(t['filter_A'] + t['demand_W']/RAIL for t in screen['values']['loads'])
    close(peak+.019+.005,actual['peak']['A'])
    return dict(pvcc_idle_A=.019,original_U6_available_A=budget['available_A'],
                existing_case=actual['peak'], ripple_added_to_budget=False,
                note='Do not add the absolute idle calculation to measured PVCC idle or to the 200 mW loss trial.')


def result():
    if not __debug__:
        raise SystemExit('Run with Python assertions enabled.')
    data,cases,checks,points,old,files = inputs()
    test = controls(cases,checks,points,old)
    reference = matched(cases,points)
    audio = audio_trial(cases,reference)
    maxima = {field:dict(case=rec['case'],value=rec[field])
              for field in audio[0] if field!='case' for rec in [max(audio,key=lambda r:r[field])]}
    assert len(audio)==18 and len(reference)==12
    return dict(inputs=files,hardware_verified=False,release=False,
       assumptions=dict(rail_V=RAIL,rise_and_fall_s=EDGE,orders=list(ORDERS),frequency_Hz=list(FREQ),
          turns_ratio=TURNS,magnetizing_H=LMAG,
          waveform='Same phase on both legs. Fixed 50% duty. No audio modulation or edge skew.',
          references='Original XAL 10 µH at 69.5 mΩ and 90 mΩ switch. Nominal 6.5 µH at 25 °C and 90 mΩ switch.',
          spread='Signs +1/-1 put the low or high value on the positive leg. L uses +1. Matched cases use the saved endpoints. Mismatched cases use the same winding and temperature with opposing L, C and DCR. No recalibration.',
          stress='Combine orthogonal matched 376 kHz ripple and saved 20 kHz currents for heat only. Capacitor estimate uses half the differential peak as a sine per leg. The separate triangle bound uses RMS sums. All capacitor ESR heat coefficients exclude the audio signal.',
          omissions='No RF core, interwinding capacitance, voltage- or current-dependent LC, capacitor ESR feedback, driver parasitics, actual controller waveform or thermal solution.'),
       checks=test,first_fit_margin_V=[r['margin_V'] for r in data['rejected_fit']],
       selected_count=18,selected_min_margin_V=data['values']['minimum']['margin_V'],
       budget=current_stamp(data),matched=reference,stress=audio,stress_maxima=maxima,**spreads(cases,points))


def main():
    output = D/'evidence/ripple.json'
    record = result()
    if sys.argv[1:]==['--check']:
        assert read(output)==record
    elif not sys.argv[1:]:
        save(output,record)
    else:
        raise SystemExit('Use review.py or review.py --check.')
    print('review.py',len(record['matched']),'balanced checks,',
          record['selected_count'],'selected endpoints,',record['trial_count'],'mismatch comparisons')
    print('Largest modeled receiver ripple',record['maxima']['receiver_uVrms'])


if __name__=='__main__':
    main()
