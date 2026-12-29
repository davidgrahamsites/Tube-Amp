"""Cross-check the final power ledgers against the drawing, source models and tied currents."""
from math import isclose
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from csv import DictReader
import json

import aux_limits as limits

R=limits.R
E=limits.E
W=R.parent
DIRS=(E,R/'control',R/'signal',W/'simulation',W/'aux-supply',W/'aux-supply'/'tools',W/'aux-supply'/'results')


def read(name):
    return json.loads((E/(name+'.json')).read_text())


def unchanged(z):
    assert not z['hardware_verified'] and not z['release']
    for key,digest in z['hashes'].items():
        paths=[p/key for p in DIRS if (p/key).is_file()]
        assert any(sha256(p.read_bytes()).hexdigest()==digest for p in paths),key


def close(a,b):
    assert isclose(a,b,rel_tol=1.e-9,abs_tol=1.e-10),(a,b)


def require_failure(fn):
    try:
        fn()
    except AssertionError:
        return
    raise AssertionError("Invalid trial passed")


def check_dc():
    jack=read("jack-budget")
    a=read("aux-currents")
    b=read("aux-limits")
    rails=b['rails']
    for z in (a,b,jack):unchanged(z)
    p=read("power-packages")['parts']
    assert rails==limits.parts_check(p)
    for key,val in [('U7','L7915CV'),('R246','14k'),('C214','1u')]:
        other=deepcopy(p)
        next(q for q in other if q['ref']==key)['mpn' if key=='U7' else 'value']=val
        require_failure(lambda:limits.parts_check(other))
    l=read('logic-budget')['budget']
    s=jack['selection']
    close(s['peak_U5_A'],l['peak_feed_A'])
    close(l['ground_A']+l['preload']['maximum_current_A']+l['max_service_A'],s['peak_U5_A'])
    close(max(t['out_A']['U5'] for t in a['rows']),l['peak_feed_A']-l['ground_A'])
    seen=set()
    for k,(x,z,y,r) in enumerate(zip(jack['rows'],jack['regulated'],a['rows'],b['rows'],strict=True)):
        assert k==x['index']==y['index']==r['index']
        assert y['digest']==x['digest']==z['digest']==r['digest']
        seen.add(y['digest'])
        assert x['KCL_A']<1.e-5 and abs(x['raw_A']-x['prior_raw_A']-.022)<1.e-10
        close(z['logic_A'],y['out_A']['U5']+y['ground_A']['U5'])
        close(z['max_feed_A'],y['out_A']['U4']+y['ground_A']['U4'])
        assert r['U4_V']>=13 and r['U5_V']>=8. and r['negative_magnitude_V'][0]>=17.5
        for part in ('U4','U5','U6','U7'):
            iw=y['out_A'][part]
            ig=y['ground_A'][part]
            direct=(r['upper_V'][part]-limits.MINIMUM[part])*iw+ig*r['upper_V'][part]
            close(direct,r['peak_W'][part])
            assert r['upper_W'][part]>=max(direct-1.e-10,r['earlier_W'][part])
        w=r['upper_W']
        second=sum(w.values())-w['U4']
        for name,(sa,sb,m) in limits.SINKS.items():
            for part in w:
                rise=sa*w['U4']+m*second if part=='U4' else sb*second+m*w['U4']
                celsius=70+rise+w[part]*{'U4':3.75,'U5':6,'U6':4,'U7':5.75}[part]
                close(celsius,r['temperatures_C'][name][part])
        if k==60:
            require_failure(lambda:limits.row_check(dict(x,neg_magnitude_V=[17.499,18]),z,y,rails,s))
            require_failure(lambda:limits.row_check(dict(x,jack_raw_A=0),z,y,rails,s))
            require_failure(lambda:limits.row_check(x,dict(z,logic_A=z['logic_A']+.001),y,rails,s))
    assert (k+1,len(seen))==(464,336)
    return a


def bridge(aux):
    b=read('bridge-budget')
    d=read('bridge-draw')
    for z in (b,d):unchanged(z)
    allowance=aux['profiles']['expansion_stress']['extra_U6_A']
    close(b['available_A'],allowance)
    for trial in b['scenarios']:
        v=trial['rail_V']
        draws=[]
        for deck in d['rows']:
            cap=max(sum(c['terms_W'].values())+sum(c['stored_rate_W'].values())+c['error_W'] for c in deck['cycles'])
            eq=max(c['filter_A'] for c in deck['cycles'])
            bias=(26+11*(v-12)/6 if trial['right_enabled'] else 16+(v-12))/1000
            expected=bias+.004+.001+eq+(cap+trial['unmodeled_W'])/v
            draws.append(expected)
        close(max(draws),trial['peak']['A'])
        close((allowance-max(draws))*v,trial['peak']['left_W'])
        assert sum(q>allowance for q in draws)==trial['over']
    assert len(b['scenarios'])==12 and len(d['rows'])==8
    with (E/'one-parts.csv').open() as fp:
        rows={r['mpn']:r for r in DictReader(fp)}
    for key,n in [('GRM21BR71H224KA01L',4),('RC0603FR-075K6L',1),('TPA3128D2DAPR',1),('XAL7030-103MEC',2)]:
        assert ('Return Carrier ' in rows[key]['uses'] and ' x'+str(n) in rows[key]['uses'])
    assert 'L7915CV' not in rows and rows['LM7915CT/NOPB']['code']=='C2865072'


def isolated():
    z=read('control-24')
    unchanged(z)
    for variant in z['scenarios']:
        inside=0
        for r in variant['states']:
            w=sum(r[k] for k in ('base_W','optical_W','led_W','guard_W','preamp_W'))+r['V']*variant['input_A']
            close(w,r['total_W'])
            close(w/r['V'],r['total_A'])
            inside+=w<=21.12 and w/r['V']<=.88
        assert inside==variant['within']
    for r in z['ramp']:
        close(r['peak_A'],50.552*(1/6732+r['across_both_uF']*.001/r['ramp_ms']))
    assert not z['purchase'] and [r['within'] for r in z['scenarios']]==[6,6,6,6,5]


if __name__=='__main__':
    bridge(check_dc())
    isolated()
    print('Verified 464 rail cases, 336 distinct input circuits, six rejected changes, eight filter runs and 30 control states.')
