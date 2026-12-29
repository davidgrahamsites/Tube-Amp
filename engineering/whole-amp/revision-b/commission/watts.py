"""Interval arithmetic for an approved resistive load. No device or file operations."""
from math import isfinite, sqrt


def require(test,message):
    if not test:
        raise ValueError(message)


def positive(x,tag):
    require(type(x) in (float,int) and isfinite(x) and x>0,tag+' must be a positive finite number')
    return x


def resistive(v,r,ev,er):
    """Bound power using absolute RMS voltage and resistance error bounds."""
    for x,name in [(v,'RMS V'),(r,'hot load'),(ev,'voltage error'),(er,'resistance error')]:
        positive(x,name)
    require(ev<v and er<r,'Unusable error bound')
    return [(v-ev)**2/(r+er),(v+ev)**2/(r-er)]


def metrics(record,config):
    s=record['metrics']['signal']
    r=config['hot_resistance_ohm']
    er=config['resistance_bound_ohm']
    ev=config['fundamental_bound_Vrms']
    et=positive(config['THD_bound_points'],'THD error')
    v=s['fundamental_rms']
    interval=resistive(v,r,ev,er)
    h=s['harmonics_rms']
    require(len(h)==10 and h[0]==v,'Check harmonic order')
    t=s['THD_pct']
    require(abs(100*sqrt(sum(a*a for a in h[1:]))/v-t)<1e-9,'THD mismatch')
    return dict(P1_W=v*v/r,P1_interval_W=interval,Pac_W=s['AC_rms']**2/r,dc_W=s['DC']**2/r,
        harmonic_power_W=sum(a*a for a in h[1:])/r,
        residual_W=max(0.,(s['AC_rms']**2-sum(a*a for a in h))/r),
        THD_pct=t,THD_interval_pct=[max(0,t-et),t+et],V1_rms=v,I1_rms=v/r)


def comparison(values):
    require(len(values)==4,'Need four complete records')
    def envelope(key):
        a,b=zip(*(v[key] for v in values),strict=True)
        return [min(a),max(b)],max(a)<=min(b)
    p,consistent_p=envelope('P1_interval_W')
    t,consistent_t=envelope('THD_interval_pct')
    return dict(P1_range_W=p,THD_range_pct=t,P1_common_interval=consistent_p,
        THD_common_interval=consistent_t,below_model_5pct_screen=t[1]<5.0,
        contains_25W_in_each=all(v['P1_interval_W'][0]<=25<=v['P1_interval_W'][1] for v in values),
        spread_W=max(v['P1_W'] for v in values)-min(v['P1_W'] for v in values),
        spread_THD_points=max(v['THD_pct'] for v in values)-min(v['THD_pct'] for v in values),
        review_required=True,operation_authorized=False)
