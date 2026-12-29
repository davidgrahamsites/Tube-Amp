"""Apply a single physical set to both response limits. Keep RF and audio drives separate."""
from math import pi
import numpy as np
import network
import pair_ac
import spread
import trials


def swap(parts):
    lp, ln, cp, cn = parts
    return [lp, ln, cn, cp]


def legs(parts, q, dcr=0, skew=0):
    lp, ln, cp, cn = parts
    copper = [q['choke_ohm']]*2 if not dcr else [t.choke for t in trials.opposed(q, r=dcr)]
    path = [q['switch_ohm']]*2 if not skew else ([.09, .135] if skew > 0 else [.135, .09])
    return tuple(network.Leg(l*1e-6, c*1e-9, r, h)
                 for l, c, r, h in zip((lp, ln), (cp, cn), copper, path, strict=True))


def audio(parts, refs):
    # Exchange both branches of the symmetric load. Differential gain must stay fixed.
    lp, ln, cp, cn = parts
    variants = np.array([parts, [ln, lp, cn, cp]])
    results = {}
    for row, _ in refs:
        v, m, _, _ = spread.estimate(row, variants, True)
        assert abs(v[0]-v[1]) < 2e-10
        results[row['case']] = dict(Vpk=float(v[0]), margin_mV=float(m[0]*1000))
    low = min(results, key=lambda key: results[key]['Vpk'])
    high = max(results, key=lambda key: results[key]['Vpk'])
    misses = sum(t['margin_mV'] < 0 for t in results.values())
    lo, hi = refs[0][0]['limits_V']
    small, large = results[low]['Vpk'], results[high]['Vpk']
    return dict(low=dict(case=low, Vpk=small, margin_mV=(small-lo)*1000),
                high=dict(case=high, Vpk=large, margin_mV=(hi-large)*1000),
                misses=misses), results


def ripple(parts, refs, points, signs=(0, -1, 1), skews=(0,)):
    for row, wire in refs:
        for sign in signs:
            for skew in skews:
                p, n = legs(parts, row['request'], sign, skew)
                for f in trials.FREQ:
                    r = network.spectrum(f, trials.ORDERS, p, n, wire, points)
                    metrics = dict(winding_mV=1e3*r['winding_Vrms'], receiver_uV=1e6*r['receiver_Vrms'],
                        choke_A=max(r['choke_Arms']), capacitor_A=max(r['capacitor_Arms']),
                        choke_mW=r['choke_mW'], switch_mW=r['switch_mW'], pair_mW=r['leg_pair_mW'],
                        cap_mW_per_mohm=r['capacitor_worst_mW_per_mohm'])
                    yield dict(case=row['case'], Hz=f, dcr=sign, switch_skew=skew, values=metrics)


def peaks(rows, locations=False):
    result = {}
    for row in rows:
        for key, value in row['values'].items():
            if key not in result or result[key]['value'] < value:
                result[key] = dict(value=value, **{k:v for k, v in row.items() if k != 'values'})
    if locations:
        return result
    return {k:v['value'] for k, v in result.items()}


def check_sign(parts, refs, points):
    # Independently stamp admittances and solve with common and differential unit inputs.
    errors = []
    for row, w in refs:
        p, n = legs(parts, row['request'])
        for f in trials.FREQ:
            h = network.harmonic(f, p, n, w, points[f])
            rev = network.harmonic(f, n, p, w, points[f])
            s = 2j*pi*f
            yp = complex(*points[f]['admittance_S']) + s*w.pF*1e-12
            yc = 1/(s*network.LMAG) + network.TURNS**2*yp/(1+w.high*yp)
            y = yc / (1 + yc*(w.low + s*w.leakage))
            a, b = (1/(leg.R+s*leg.L) for leg in (p, n))
            coeff = [[a+s*p.C+y, -y], [-y, b+s*n.C+y]]
            vp, vn = np.linalg.solve(coeff, [[a, .5*a], [b, -.5*b]])
            common, diff = vp-vn
            direct, _ = pair_ac.forward(f, y, p.R, *parts)
            errors.extend((abs(common-h['winding']), abs(diff-direct), abs(common/diff-h['ratio']),
                           abs(h['winding']+rev['winding']), abs(h['receiver']+rev['receiver']),
                           abs(h['ip']-rev['ine'])))
    assert max(errors) < 1e-10
    return max(errors)
