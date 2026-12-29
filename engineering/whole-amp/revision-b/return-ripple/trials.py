"""Compare actual selected endpoint values with independent opposite-leg spreads."""
from itertools import product
from math import hypot, pi, sqrt
from network import Leg, Winding, RAIL, EDGE, source, harmonic, spectrum
from sample import FREQ, ORDERS
from inputs import close
from exact import response


def winding(row):
    a = row['fit']['winding']
    return Winding(a['Rlowcopper'],a['Rhighcopper'],a['Lleak'],row['request']['pf'])


def balanced(q):
    return Leg(q['L_uH']*1e-6,q['C_nF']*1e-9,q['choke_ohm'],q['switch_ohm'])


def opposed(q, l=1, c=1, r=1, catalog=False):
    """The two parts share the same temperature. A positive sign puts the lower value first."""
    dl, dc = (.20,.10) if catalog else (.002,.001)
    dcr = .0125*(1+.00393*(5+q['rise_K']))
    return tuple(Leg(6.5e-6*(1+l*dl*s),680e-9*(1+c*dc*s),dcr*(1+r*.1*s),q['switch_ohm'])
                 for s in (-1,1))


def controls(cases,tests,points,old):
    direct = []
    for t in tests:
        row, = [v for v in cases if v['case']==t['case']]
        p,n = opposed(row['request'])
        w = winding(row)
        s = t['sample']
        a = t['elements']
        for leg,tag in ((p,'p'),(n,'n')):
            for ref,x in (('Rbridge',leg.R), ('Lfilter',leg.L), ('Cfilter',leg.C)):
                close(a[ref+tag],x)
        assert all(a[k]==v for k,v in row['fit']['winding'].items())
        h = harmonic(s['hz'],p,n,w,points[s['hz']])
        errors = {k:abs(h[k]/complex(*v)-1) for k,v in s.items() if k!='hz'}
        assert max(errors.values()) < .0001 and max(errors['ip'],errors['ine']) < 1e-7
        direct.append(dict(case=t['case'], hz=s['hz'], relative_phasor_errors=errors))
    historical = []
    for ref in old:
        f = ref['carrier_Hz']
        for term in ref['terms']:
            close(source(term['Hz'],term['order']),term['common_input_Vpk'])
        if ref['positive_uH']!=ref['negative_uH']:
            continue
        leg = Leg(ref['positive_uH']*1e-6,680e-9,.0695,.09)
        z = spectrum(f,ORDERS,leg,leg,winding(cases[0]),points)
        assert z['winding_Vrms']==z['receiver_Vrms']==0.
        historical.append(max(abs(x-y) for x,y in zip(z['choke_Arms'],ref['leg_five_terms_Arms'],strict=True)))
    assert len(historical)==6 and max(historical)<1e-7
    return dict(bench=False,direct=direct,reference_count=len(historical),max_historical_error_A=max(historical))


def matched(cases,points):
    rows = []
    e = [balanced(cases[i]['request']) for i in (0,1)]
    specs = {'XAL10':Leg(10e-6,680e-9,.0695,.09),
             'WE6.5':Leg(6.5e-6,680e-9,.0125*(1+.00393*5),.09),
             'hot':e[0],'room':e[1]}
    for name,leg in specs.items():
        for f in FREQ:
            z = spectrum(f,ORDERS,leg,leg,winding(cases[0]),points)
            t = response(leg,f,RAIL,EDGE)
            correction = t['leg_rms_A']/z['choke_Arms'][0]-1.
            assert 0 < correction < .0001
            assert z['winding_Vrms']==z['receiver_Vrms']==0.
            close(z['choke_Arms'][0],z['capacitor_Arms'][1])
            rows.append(dict(test=name,Hz=f,L_uH=leg.L*1.e6,C_nF=leg.C*1.e9,
                             switch_mohm=leg.switch*1.e3,choke_mohm=leg.choke*1.e3,
                             leg_Arms=z['choke_Arms'][0],filter_Vrms=z['common_Vrms'],filter_upper_V=z['filter_ac_upper_V'],
                             choke_pair_mW=z['choke_mW'],switch_pair_mW=z['switch_mW'],
                             leg_pair_mW=z['leg_pair_mW'],exact=t,relative_RMS_correction=correction))
    return rows


def audio_trial(cases,reference):
    """Combine separate signals only as an uncorrelated stress estimate. Do not alter a rail budget."""
    results = []
    for case in cases:
        q = case['request']
        leg = balanced(q)
        values = case['cycles']
        current = max(max(c['rms_A'][k] for k in ('positive','negative')) for c in values)
        peak = max(c['peak_A'] for c in values)
        bound = max(max(c['rms_A'][k] for k in ('positive','negative'))+c['rms_A']['low'] for c in values)
        diff = max(c['low_terminal_peak_V'] for c in values)
        cap_sine = pi*q['hz']*leg.C*diff/sqrt(2)
        assert cap_sine<bound
        ref, = [r for r in reference if r['test']==('room' if q['side'] else 'hot') and r['Hz']==376000]
        ct = ref['exact']
        rss = hypot(current,ct['leg_rms_A'])
        pair_sq = max(sum(c['rms_A'][k]**2 for k in ('positive','negative')) for c in values)+2*ct['leg_rms_A']**2
        results.append(dict(case=case['case'],audio_leg_rms_A=current,audio_peak_A=peak,
            audio_cap_sine_Arms=cap_sine,audio_cap_triangle_bound_A=bound,
            leg_rss_A=rss,peak_sum_A=peak+ct['peak_A'],cap_sine_rss_A=hypot(cap_sine,ct['leg_rms_A']),
            cap_triangle_sum_bound_A=bound+ct['leg_rms_A'],
            cap_peak_estimate_V=RAIL/2+diff/2+ref['filter_upper_V'],
            choke_pair_rss_mW=1000*leg.choke*pair_sq,switch_pair_rss_mW=1000*leg.switch*pair_sq))
    return results


def spreads(cases,points):
    detail = []
    diagnostics = []
    index = []
    for row in cases:
        q, w = row['request'],winding(row)
        for f in FREQ:
            z = spectrum(f,ORDERS,*opposed(q),w,points)
            detail.append(dict(case=row['case'],Hz=f,low_mVrms=1000*z['winding_Vrms'],
                 port_mVrms=1000*z['port_Vrms'],receiver_uVrms=1e6*z['receiver_Vrms'],
                 higher_cap_Arms=max(z['capacitor_Arms'])))
            # Four independent relative signs. Swapping both legs preserves magnitudes.
            for c,r in product((1,-1),repeat=2):
                p,n = opposed(q,1,c,r)
                d = z if (c,r)==(1,1) else spectrum(f,ORDERS,p,n,w,points)
                index.append(dict(case=row['case'],Hz=f,sign_C=c,sign_DCR=r,
                    winding_mVrms=1000*d['winding_Vrms'],receiver_uVrms=1e6*d['receiver_Vrms'],
                    port_mVrms=1000*d['port_Vrms'],max_cap_Arms=max(d['capacitor_Arms']),
                    max_leg_Arms=max(d['choke_Arms']),pair_mW=d['leg_pair_mW']))
            if row['case']!='1000-0.7-0-20000-1200':
                continue
            for mode,flags in [('selected',(1,1,1)),('L_only',(1,0,0)),('C_only',(0,1,0)),
                               ('DCR_only',(0,0,1)),('opposite_C',(1,-1,1)),('catalog',(1,1,1)),
                               ('XAL_LC',(1,1,0)),('switch_trial',(0,0,0))]:
                p,n = opposed(q,*flags,catalog=mode=='catalog')
                if mode=='XAL_LC':
                    p,n = Leg(9.98e-6,p.C,.0695,.09),Leg(10.02e-6,n.C,.0695,.09)
                if mode=='switch_trial':
                    p = Leg(p.L,p.C,p.choke,.09)
                t = spectrum(f,ORDERS,p,n,w,points)
                reverse = spectrum(f,ORDERS,n,p,w,points)
                close(t['receiver_Vrms'],reverse['receiver_Vrms'])
                close(t['choke_Arms'][0],reverse['choke_Arms'][1])
                x = harmonic(f,p,n,w,points[f])
                y = harmonic(f,n,p,w,points[f])
                close(abs(x['receiver']+y['receiver']),0.)
                diagnostics.append(dict(mode=mode,Hz=f,**t))
    assert len(detail)==54 and len(index)==216
    keys = ['winding_mVrms','receiver_uVrms','port_mVrms','max_cap_Arms','max_leg_Arms','pair_mW']
    maxima = {key:max(index,key=lambda a:a[key]) for key in keys}
    return dict(same_direction=detail,diagnostics=diagnostics,trial_count=len(index),maxima=maxima)
