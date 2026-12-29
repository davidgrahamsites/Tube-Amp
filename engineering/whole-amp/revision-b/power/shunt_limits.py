"""Hold both winding trips fixed. Reuse the earlier healthy-input and late-trip bounds."""
from math import prod
from pathlib import Path
import json

SIM=Path(__file__).resolve().parents[2]/'simulation'
BASE=SIM/'preamp-winding-threshold.json'
ADC=SIM/'winding-sensor-margin.json'
SLOW=.275
FAST=.450
FIXED=.002
TRIALS=[
    ('WSK2512R1000BEA',.015,35,75,'existing'),
    ('WSK2512R1000BEA',.015,35,40,'cooler'),
    ('Y14870R10000B9R',.015,15,75,'CSM2512'),
    ('CSM2512F 100 mΩ',.006,10,75,'foil_family')]


def budget(drift,tcr,rise,electronics=FIXED):
    return [prod(1+sign*x for x in (drift,tcr*1.e-6*rise,electronics))for sign in (-1,1)]


def curve():
    prior=json.loads(BASE.read_bytes())
    adc=json.loads(ADC.read_bytes())
    assert adc['adc']=='ADS131M04' and adc['shunt_ohm']==.1
    assert adc['acceptance_gain_error']==.025 and adc['acceptance_offset_V']==.0002
    assert prior['within_converter_range'] and not prior['hardware_verified']
    return prior


def verify_bounds(gain,offset,prior):
    # Scale the old ABSOLUTE upper and lower indications. Positive RMS filters preserve order.
    assert 0<=gain<=.0201 and 0<=offset<=.0001
    high=(1+gain)/(1+.025)
    low=(1-gain)/(1-.025)
    half=.300/(2*(2**23-1))
    assert offset+half<=min(high,low)*(.0002+half)
    for k in range(30001):
        i=k/10000
        lo=max(0,i*(1-gain)-(offset+half)/.1)
        hi=i*(1+gain)+(offset+half)/.1
        assert lo>=low*max(0,i*.975-(.0002+half)/.1)-1.e-12
        assert hi<=high*(i*1.025+(.0002+half)/.1)+1.e-12
    healthy=prior['highest_healthy_A']*high
    fast=prior['highest_healthy_fast_A']*high
    under=low*prior['maximum_near_rating_underread_A']-(low-1)*.248
    ceiling=min(low*prior['minimum_indicated_at_rating_A'],.288-under)
    timing=min((r for r in prior['candidates'] if r['threshold_A']>=SLOW/low),
               key=lambda q:q['threshold_A'])
    cut=timing['tightest_timing']['cut_margin_s']
    ok=healthy<SLOW<ceiling and fast<FAST and cut>0
    return dict(healthy_A=healthy,fast_A=fast,ceiling_A=ceiling,underread_A=under,
         healthy_margin_A=SLOW-healthy,fast_margin_A=FAST-fast,fault_margin_A=ceiling-SLOW,
         timing_reference_A=timing['threshold_A'],timing_margin_s=cut,
         timing_case=timing['tightest_timing'],prior_model_only=ok)


def offers(cal):
    assert cal['retained_shunt']==TRIALS[0][0] and cal['alternate_shunt']==TRIALS[2][0]
    assert cal['offset_target_V']==.0001 and cal['electronics_residual_allocation']==FIXED
    original=curve()
    base=verify_bounds(.02,.0001,original)
    assert abs(base['healthy_A']-cal['highest_healthy_bound_A'])<1.e-12
    assert abs(base['ceiling_A']-cal['slow_overload_ceiling_A'])<1.e-12
    yield dict(label='CB349',gain=.02,offset_V=.0001,prior=base,part='Fixed budget')
    for name,drift,tcr,dt,k in TRIALS:
        interval=budget(drift,tcr,dt)
        err=max(1-interval[0],interval[1]-1)
        for variant,target in (('existing','existing'),('CSM2512','alternate')):
            if k==variant:
                assert max(abs(a-b)for a,b in zip(interval,cal['fitted_channel_gain_interval'][target],strict=True))<1.e-12
        yield dict(label=k,part=name,life_allowance=drift,TCR_ppm_K=tcr,departure_K=dt,
             factor=interval,gain=err,offset_V=.0001,prior=verify_bounds(err,.0001,original))
    # In the alternate, tighter specification, do not assume a part can meet the target.
    yield dict(label='gain_target',part='Unallocated limit',gain=.018,offset_V=.0001,
               prior=verify_bounds(.018,.0001,original))


def excursion(gain):
    return ((1+gain)/(1+.015)/(1+FIXED)-1)/(35.e-6)
