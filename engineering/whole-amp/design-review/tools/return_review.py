"""Exercise R909 adjustment and the one-stage filter against the correct reference."""
from hashlib import sha256
from itertools import product
from math import log10,pi
import json
from native_checks import OUT,WHOLE

SIM=WHOLE/'simulation'
SOURCES=['mable-filter-trial','mable-return-gain-trim','one-stage-filter-bench',
         'mable-parallel-rated-speaker','mable-parallel-108-rating']
NAMES=['Rtop','Rbottom','Rlp1','Rlp2','Ccouple','Clpfb','Clpg','Reqchip']
NOMINAL=(43200,5110,5490,10000,2.2e-6,1.5e-9,820e-12,60000)
RF=18200+20000


def get(name):
    return json.loads((SIM/(name+'.json')).read_text())


def transfer(hz,parts=NOMINAL,loaded=True):
    rt,rb,r1,r2,ci,cf,cg,rl=parts
    s=2j*pi*hz
    z=rt+1/(s*ci)
    a=1+s*cg*(r1+r2)+s*s*r1*r2*cg*cf
    b=s*cg*(1+s*r2*cf)
    h=1/(a*(1+z/rb)+z*b)
    return h*rl/(rl+1/(s*1.5e-6)) if loaded else h


def ranges(leg,geometry):
    g0=1+RF/leg
    r_min,r_max=geometry['guaranteed_available_ground_leg_ohm']
    feedback_tol=geometry['fixed_fraction']
    def needed(scale,fb):
        return fb/(g0/scale-1)
    # Sallen-Key stage with ideal followers. The 1.5 uF load coupling stays nominal.
    tol=[.001]*4+[.05]*3+[.20]
    ratios=[]
    h=abs(transfer(1000))
    for sign in product((-1,1),repeat=len(tol)):
        parts=[n*(1+t*s) for n,t,s in zip(NOMINAL,tol,sign,strict=True)]
        ratios.append((abs(transfer(1000,parts))/h,parts))
    limit={}
    for label,pair,db,sign,end in [('low',min(ratios),19,-1,r_min),('high',max(ratios),21,1,r_max)]:
        scale,parts=pair
        bridge=10**((db-20)/20)
        fb=RF*(1+sign*feedback_tol)
        nom=needed(bridge,RF)
        req=needed(scale*bridge,fb)
        reserve=g0/(1+fb/end)/(scale*bridge)
        limit[label]=dict(bridge_dB=db,filter_relative_gain=scale,values_SI=dict(zip(NAMES,parts)),
                     feedback_ohm=fb,nominal_leg_ohm=nom,leg_with_feedback_limit_ohm=needed(bridge,fb),
                     required_leg_ohm=req,available_limit_ohm=end,remaining_ohm=sign*(end-req),
                     additional_gain_ratio_at_end=reserve,gain_change_pct_at_end=100*(reserve-1),
                     gain_change_dB_at_end=20*log10(reserve))
    return dict(model='Endpoint sensitivity at 1 kHz. Use CB-495 calibration as the baseline. Assume an ideal follower and reference. Include 1.5 µF nominal load coupling and 48 to 72 kΩ bridge input. Keep the winding, source, U901 response and receiver fixed. No allowance for actual probe or winding error.',
        relative_tolerance=dict(zip(NAMES,tol)),filter_endpoint_combinations=len(ratios),
        evaluated_combinations=len(ratios)*4,feedback_fraction=feedback_tol,
        end_reserve_ohm=geometry['reserve_per_end_ohm'],available_leg_ohm=[r_min,r_max],endpoints=limit)


def main():
    trial=get(SOURCES[0])
    one=trial['rows']['one_stage']
    geometry=get(SOURCES[1])['upstream_filter_and_gain_limits']
    leg=geometry['fixed_ohm']+one['trimmer_ohm']
    old=geometry['fixed_ohm']+trial['rows']['two_stage']['trimmer_ohm']
    nominal_gain=1+RF/leg
    old_gain=1+RF/old
    assert abs(float(get(SOURCES[-1])['configuration']['fixed_return_gain_leg_card'].split()[-1])-leg)<1e-6
    assert f"{one['trimmer_ohm']:.3f}" in get(SOURCES[-2])['configuration']['effects_return']
    assert abs(leg-7851.1092544078)<1e-6
    readings=get(SOURCES[2])['readings']
    reference=[]
    for r in readings:
        hz=r['frequency_Hz']
        ideal=1000*abs(transfer(hz,loaded=False))
        assert abs(ideal-r['ideal_follower_mVrms'])<1e-8
        reference.append(dict(Hz=hz,ideal_mVrms=ideal,model_mVrms=r['output_AC_mVrms']))
    values=ranges(leg,geometry)
    # Positive monotonicity in scale and RF selects the extrema of all 256 x 4 combinations.
    assert all(e['remaining_ohm']>0 for e in values['endpoints'].values())
    active=one['active']['points_dB']
    full=next(r for r in one['strong_1p35Vpk'] if r['Hz']==20000)
    pairs=[]
    for p in one['spring_active_timing_cap_limits']:
        db=(p['dB_at_20k']-active['20000'])-(p['dB_at_1k']-active['1000'])
        pairs.append(dict(fb_pF=p['feedback_pF'],ground_pF=p['ground_pF'],tolerance_pct=p['cap_tolerance_pct'],
                     normalized_delta_dB=db,linear_prediction_Vpk=full['JR1']['fundamental_Vpk']*10**(db/20)))
    result=dict(hardware_verified=False,source_sha256={name+'.json':sha256((SIM/(name+'.json')).read_bytes()).hexdigest() for name in SOURCES},
                feedback_ohm=RF,base_ohm=geometry['fixed_ohm'],one_stage_leg_ohm=leg,two_stage_leg_ohm=old,
                one_stage_gain=nominal_gain,two_stage_gain=old_gain,frozen_10k_gain=1+RF/10000,
                change_pct=100*(old_gain/nominal_gain-1),change_dB=20*log10(old_gain/nominal_gain),
                low_level_target_Vrms=trial['low_level_target_Vrms'],reference_check=reference,
                range_screen=values,normalized_small_signal_predictions=pairs,
                model='U901 ideal closed loop and relative filter transfer. A physical R909 setting must follow the measured winding and bridge. See the separately simulated transients for the strong tone.')
    (OUT/'return.json').write_text(json.dumps(result,indent=2,allow_nan=False,ensure_ascii=False)+'\n')
    for label,e in values['endpoints'].items():
        print(label,*(round(e[k],6) for k in ('required_leg_ohm','remaining_ohm','gain_change_pct_at_end','gain_change_dB_at_end')))
    print([(row['fb_pF'],row['ground_pF'],round(row['linear_prediction_Vpk'],3)) for row in pairs])


if __name__=='__main__':
    main()
