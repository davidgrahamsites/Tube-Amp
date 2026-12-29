"""Continuous warm bounds for the output heater and the two conductors in its lead pair."""
from pathlib import Path
from itertools import product
import sys
from heater_profiles import h,read,sha,dump,E,R,PRIOR,OUT as PROFILES

OUT=E/'heater-wire.json'
THERMAL=R/'evidence/heater-midpoint.json'
OLD=R/'evidence/wire-screens.json'
ENDS=R/'evidence/one-uses.csv'
GEOM=E/'power-geometry.json'
TABLE='https://t3.lappcdn.com/fileadmin/catalog/en_T_pdf/T11_Conductor_resistances_and_strand_structure_metric_int.pdf#page=1'
R20={'plain':{1.5:13.3,2.5:7.98},'coated':{1.5:13.7,2.5:8.21}}
GAIN=(.99,1.01)
WIRE=.020
BALLAST=(.22*.95,.22*1.05)
RL=(h.equivalent(h.NOMINAL)*.9,h.equivalent(h.NOMINAL)*1.1)


def limits(row):
    """Enclose every component value in its given interval. Hold the source within the same profile."""
    a,b=RL
    x,y=(r*row['original'][-1]['source_V'] for r in h.TOL)
    s=row['winding']['source_ohm']
    c,d=BALLAST
    u,v=h.BYPASS
    low_parallel=u*c/(u+c)
    high_parallel=v*d/(v+d)
    assert 0<low_parallel<high_parallel<c<d<a
    # The inserted state needs measured winding voltage >= release. The bypass needs <= insert.
    inserted_min=max(x*a/(s+a+d+WIRE),h.RELEASE/GAIN[1]*a/(a+d+WIRE))
    inserted_max=y*b/(s+b+c)
    bypass_min=x*a/(s+a+high_parallel+WIRE)
    bypass_max=min(y*b/(s+b+low_parallel),h.INSERT/GAIN[0]*b/(b+low_parallel))
    lo,hi=[],[]
    amp=[]
    # Eliminate impossible states using winding voltage. Socket extrema alone
    # can overlap because they use different loads for the high and low ends.
    max_insert_sense=y*GAIN[1]*(b+d+WIRE)/(s+b+d+WIRE)
    min_bypass_sense=x*GAIN[0]*(a+low_parallel)/(s+a+low_parallel)
    insert_ok=max_insert_sense>=h.RELEASE-1.e-12
    bypass_ok=min_bypass_sense<=h.INSERT+1.e-12
    assert insert_ok or bypass_ok
    if insert_ok:
        assert inserted_min<=inserted_max+1.e-12
        lo.append(inserted_min)
        hi.append(inserted_max)
        amp.append(y/(s+a+c))
    if bypass_ok:
        assert bypass_min<=bypass_max+1.e-12
        lo.append(bypass_min)
        hi.append(bypass_max)
        amp.append(min(y/(s+a+low_parallel),h.INSERT/GAIN[0]/(a+low_parallel)))
    i=max(amp)
    # d/dB of B/(s+load+wire+B)^2 remains positive for all specified B.
    bound=max(d*(y/(s+a+d))**2 if insert_ok else 0.,(i*high_parallel)**2/c if bypass_ok else 0.)
    q=dict(socket_low_V=min(lo),socket_high_V=max(hi),current_A=i,wire_W=i*i*WIRE,
           ballast_W=bound,switch_W=i*i*v if bypass_ok else 0.,matched_midpoint_unit_W=max(hi)**2/(16*100.),
           per_warm_filament_W=max(hi)**2/(4.2*.9),pilot_W=max(hi)**2/(42.*.9),
           secondary_copper_W=i*i*row['winding']['Rh_ohm'])
    for trial in row['tests'].values():
        a=trial['limits']['allowed']
        assert q['socket_low_V']<=a['socket_V_min']['value']+1.e-10
        assert q['socket_high_V']>=a['socket_V_max']['value']-1.e-10
        for field,n in [('current_A','current_A'),('ballast_W','ballast_W'),('switch_W','switch_pair_W'),
                        ('wire_W','wire_W'),('per_warm_filament_W','V5_W'),('pilot_W','pilot_W')]:
            assert q[field]+1.e-10>=a[n+'_max']['value'],(n,q,a[n+'_max'])
    return q,dict(max_insert_sense_V=max_insert_sense,min_bypass_sense_V=min_bypass_sense,
                  inserted=insert_ok,bypass=bypass_ok)


def cables(i,old):
    # 1 ohm per km equals 1 milliohm per meter. Include both conductors and no contact in this number.
    out=[]
    for material,area,length,temp in product(R20,(1.5,2.5),(.25,.35,.60),(80.,105.)):
        r20=R20[material][area]
        r=2*length*r20*(1+.00393*(temp-20))
        spare=WIRE*1000-r
        if material=='plain' and temp==80.:
            q,=[v for v in old if v['area_mm2']==area and v['one_way_m']==length]
            assert abs(r-q['hot_pair_mohm'])<1.e-10
            assert abs(spare-q['remaining_heater_mohm'])<1.e-10
        out.append(dict(surface=material,area_mm2=area,length_m=length,temperature_C=temp,
             R20_ohm_km=r20,both_mohm=r,contact_budget_mohm=spare,
             equal_share_four_mohm=spare/4 if spare>0 else None,drop_mV_at_bound=r*i,
             copper_W_at_bound=r*i*i*.001,exceeds_without_joints=spare<0))
    return out


def inspect():
    q=read(THERMAL)
    assert q['sources'][str(PRIOR.relative_to(R.parents[2]))]==sha(PRIOR)
    v=q['output']
    assert v['each_ohm']==100 and v['nominal_A']==.0315 and v['cases']['healthy']['arm_ohm']==[100,100]
    assert 'Heaters,Output midpoint,MF0207FTE52-100R,8,' in ENDS.read_text()
    p=read(GEOM)['parts']['J1108']['pads']
    assert sorted(k[1] for k in p if k[0])==['PRE_HEAT_A','PRE_HEAT_B']
    q=h.branches(6.3,h.NOMINAL)
    per=q['midpoint_each_W']/4
    assert abs(per*8-v['nominal_W'])<1.e-12
    return dict(arm_ohm=100.,per_arm=4,each_W_at_6p3=per,
           separate_8V_stress_W={k:r['heat_W']for k,r in v['cases'].items()},J1108='preamp only')


def compute():
    inputs=[Path(__file__),Path(h.__file__),PROFILES,THERMAL,GEOM,ENDS,OLD,PRIOR]
    doc=read(PROFILES)
    assert doc['inputs']['heater_link.py']==sha(Path(h.__file__))
    assert all(sha(E/r['path'])==r['sha256']for r in doc['rows'])
    by,states={},{}
    for r in doc['rows']:
        by[r['path']],states[r['path']]=limits(r)
    high={k:(min if k=='socket_low_V' else max)(v[k]for v in by.values())for k in next(iter(by.values()))}
    assert high['current_A']>=doc['summary']['common']['allowed']['current_A_max']['value']
    first=min(doc['rows'],key=lambda r:by[r['path']]['socket_low_V'])
    budget=first['low_socket_wire_limit_ohm']
    wire=cables(high['current_A'],read(OLD)['wire']['heater_pairs'])
    return dict(inputs={f.name:sha(f)for f in inputs},bound=high,limits_by_profile=by,possible_states=states,
            lowest=first['path'],boundary_ohm=budget,wire_allowance_ohm=WIRE,
            low_margin_V=high['socket_low_V']-h.LOW,high_margin_V=h.HIGH-high['socket_high_V'],
            cable=wire,source=TABLE,midpoint=inspect(),hardware_verified=False,release=False,
            method='Continuous warm bounds within each reconstructed profile. Keep winding current outside the heater branch fixed. The direct winding feasibility checks remove inaccessible states. The socket voltage bound and each state threshold enclose all allowed points, including the gap where both states are stable. Extremes need not coincide. The matched 100 ohm midpoint estimate is per resistor. Treat the earlier 8 V midpoint survival record separately. Each cable length is one way. The complete 20 milliohm path includes terminations. Hot resistance does not qualify insulation or current rating.')


if __name__=='__main__':
    data=compute()
    if '--check'in sys.argv:assert data==read(OUT)
    else:dump(OUT,data)
    print('heater_wire.py',data['lowest'],data['boundary_ohm'],data['bound'])
