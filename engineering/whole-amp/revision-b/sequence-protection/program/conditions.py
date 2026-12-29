"""Bound the bias track and quantify the current reduction required before a request."""
from math import sqrt
from divider import ph,BASE,ARCHIVE,SEQUENCE
from rails import VREF_MAX,IADJ_MAX

RATED=ARCHIVE/'combined-offCguard-132.json'
BEFORE=ARCHIVE/'combined-offC-132.json'
FLOOR=SEQUENCE/'evidence/nominal.json'
WIPER=BASE/'drawings'/'pc_high.py'

def arm(row):
    # The 21 k setting is a separate control. Use the actual modeled source at
    # the end of the solve. Use the ideal unloaded divider only as a sensitivity.
    v=row['final_slow_nodes_V']
    assert v['bias_filter']<v['bias_out']<0
    cases={}
    for name,r in (('normal',21000),('open_contact',50000),('strap_short',0)):
        q=abs(v['bias_filter'])/(22000+33000+r)
        p=.5*(125-100)/(125-70)
        cases[name]=dict(active_ohm=r,ideal_tap_V=-q*(33000+r),ideal_A=q,ideal_W=q*q*r,
                 full_track_hot_W=p,active_hot_W=p*r/50000)
    # Heat density scales with active track length. The highest-value trim
    # gives the smallest allowance at a fixed 21 k setting.
    q=abs(v['bias_out'])/(21000+33000)
    cap=.5*(125-100)/(125-70)*21000/55000
    return dict(model_tap_V=v['bias_out'],model_filter_V=v['bias_filter'],
        series_A=q,track_V=q*21000,track_W=q*q*21000,
        hot_fraction_in_55k=21000/55000,hot_power_screen_W=cap,
        hot_track_voltage_screen_V=min(300,sqrt(21000*cap)),
        cases=cases,contact_rating_confirmed=False,fit_confirmed=False)

def package(row):
    rec=row['last_four_100ms'][-1]['bank_and_pass']
    v=rec['cb506_regdiff']
    i=rec['cb506_pass']
    assert v['min']>0 and i['min']>0
    # RS feed includes the input capacitor. This is a steady stress screen.
    # Do not use input current in place of the transient regulator current.
    bound=v['max']*i['max']+IADJ_MAX*VREF_MAX
    return dict(input_drop_V=[v['min'],v['max']],feed_A=[i['min'],i['max']],
        feed_mean_A=i['mean'],b_pre_V=rec['b_pre']['mean'],b_early_V=rec['b_early']['mean'],
        input_product_screen_W=bound,air_for_125C_at_180_C=125-180*bound,
        air_for_125C_at_160_C=125-160*bound,
        at_100C_180_C=100+180*bound,at_100C_160_C=100+160*bound,
        static_40V_at_peak_feed_W=40*i['max']+IADJ_MAX*VREF_MAX,
        static_current_for_625mW_at_40V_A=(.625-IADJ_MAX*VREF_MAX)/40)

def run():
    original,old=[ph.read(f)['runs'][-1]for f in (RATED,BEFORE)]
    assert original['input_mVpk']==old['input_mVpk']
    assert original['steps_per_cycle']==old['steps_per_cycle']==256
    assert 'Keep the wiper tied to pin 3' in WIPER.read_text()
    step=original['steady_winding_sensor']['guard']['extra_at_same_rail_mA']/1000
    seq=ph.read(FLOOR)
    high=[r['options']['CB349'] for r in seq['rows']if r['line_V']==132]
    worst=max(y['open_A']for x in high for y in x['histories'])
    prior=lambda r:r['last_four_100ms'][-1]['winding_rms_A']['bias_tap']
    true_delta=prior(original)-prior(old)
    observed=lambda r:r['steady_winding_sensor']['final']['slow_A']
    observed_delta=observed(original)-observed(old)
    target=worst-seq['limits_A']['open_A']
    assert target>0 and step>0 and true_delta>0
    return dict(inputs={p.name:ph.sha(p)for p in (RATED,BEFORE,FLOOR,WIPER)},pre=package(original),
      required_A=target,high_line_replay_A=worst,changed_guard_A=step,
      actual_tap_change_A=true_delta,ratio=true_delta/step,needed_DC_estimate_A=target*step/true_delta,
      different_meter_change_A=observed_delta,bias=arm(original))
