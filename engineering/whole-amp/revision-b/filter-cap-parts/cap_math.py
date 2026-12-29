"""Electrical screens for one shunt on each matched bridge leg. No new waveform solves."""
from math import pi, sqrt, hypot


def stress(reference, fitted):
    cases = fitted['cases']
    assert len(cases) == 54 and len({c['case'] for c in cases}) == 54
    settings = reference['assumptions']
    assert settings['orders'] == [1,3,5,7,9] and settings['frequency_Hz'] == [376000,400000,424000]
    assert settings['rail_V'] == 15 and settings['rise_and_fall_s'] == 4e-9
    carriers = {(r['test'],r['Hz']):r for r in reference['matched']}
    groups = {}
    for row in cases:
        q = row['request']
        assert q['part'] == '744325650' and q['allowance']['capacitor'] == .001
        assert q['allowance']['inductor'] == .002 and q['hz'] in (20,1000,20000)
        assert [a['cycle'] for a in row['cycles']] == [17,18]
        # Matched legs in this trial put half of differential audio on each capacitor.
        audio_pk = max(a['low_terminal_peak_V'] for a in row['cycles'])/2
        audio_rate = 2*pi*q['hz']*audio_pk
        sine = q['C_nF']*1.e-9*audio_rate/sqrt(2)
        upper = max(max(c['rms_A']['positive'],c['rms_A']['negative'])+c['rms_A']['low']
                    for c in row['cycles'])
        assert sine <= upper
        for f in settings['frequency_Hz']:
            z = carriers['room' if q['side'] else 'hot',f]
            for part in ('C_nF','L_uH'):
                assert abs(q[part] - z[part]) < 1e-9
            for name in ('choke','switch'):
                assert abs(1000*q[name+'_ohm'] - z[name+'_mohm']) < 1e-9
            idle = z['exact']['leg_rms_A']
            bound = audio_pk+z['filter_upper_V']
            rms = hypot(sine,idle)
            rec = dict(case=row['case'],carrier_Hz=f,cap_nF=q['C_nF'],audio_Vpk=audio_pk,
                audio_Arms=sine,carrier_Arms=idle,combined_Arms=rms,combined_triangle_A=upper+idle,
                upper_V=7.5+bound, lower_V=7.5-bound, heat_at_10_mohm_mW=rms**2*10,
                slew_V_us=audio_rate/1e6+z['exact']['peak_A']*1000/q['C_nF'])
            groups.setdefault(str(q['hz']),[]).append(rec)
    assert len(groups) == 3 and all(len(v)==54 for v in groups.values())
    maxima = {hz:{k:(min if k=='lower_V' else max)(v,key=lambda x:x[k])
                  for k in ('audio_Arms','combined_Arms','combined_triangle_A','upper_V','lower_V','slew_V_us')}
              for hz,v in groups.items()}
    return dict(audio_cases=54, spectra=162, nominal_DC_V=7.5, cycles=[17,18],
                provisional=True, by_audio_Hz=maxima,
                matched_idle_Arms={str(f):max(z['carrier_Arms'] for z in groups['20000']
                      if z['carrier_Hz']==f) for f in settings['frequency_Hz']})


def selection(pair):
    experiment = pair['choices']['X2']
    assert experiment['parts'] == [6.37,6.63,693.6,666.4]
    assert pair['neighborhood']['fractions']['mean_C'] == .002
    assert pair['neighborhood']['fractions']['delta_C_minus_L'] == [-.002,0.,.002]
    receiver = experiment['all_DCR']['capacitor_A']['value']
    def band(t):
        return [680*(1-t),680*(1+t)]
    def ceramic(v):
        factor = 1-7.5/v
        return dict(rated_V=v,factor=factor,typical_example_nF=680*factor,
                    initial_high_example_nF=748*factor,
                    initial_for_680_nF=680/factor,
                    initial_for_X2_nF=[x/factor for x in experiment['parts'][2:]])
    def resonance(hz):
        return 1e9/((2*pi*hz)**2*680e-9)
    return dict(original_nF=band(.001),pair_mean_nF=band(.002),X2=experiment['parts'],
                X2_cap_idle_Arms=receiver,
                ceramic= [ceramic(v) for v in (50,100,250)],
                ceramic_band_nF=band(.1),film_band_nF=band(.05),
                peak_single_loss_fraction_for_X2={str(hi):1-693.6/hi for hi in (714,748)},
                inductance_to_series_resonance_nH={str(f):resonance(f) for f in (400000,9*424000)},
                series_nH_for_0p1pct_at_20kHz=resonance(20000)*.001/1.001)
