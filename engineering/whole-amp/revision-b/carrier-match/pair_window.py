"""Compare crossed LC products and discrete perturbations of pair means, spread and resistance."""
from itertools import product
import numpy as np
import network
import spread
import trials
from pairing import audio, check_sign, legs, peaks, ripple, swap

SETTINGS = {'N': [6.5, 6.5, 680., 680.], 'X2': [6.37, 6.63, 693.6, 666.4],
            'X5': [6.175, 6.825, 714., 646.], 'X10': [5.85, 7.15, 748., 612.]}
SPLITS = (0., .002, .005, .01, .02, .03, .04, .05)
LEVELS = (-1, 0, 1)


def candidate(key, parts, refs, points):
    lp, ln, cp, cn = parts
    assert abs(lp*cp-ln*cn) < 1e-9 and lp+ln == 13. and cp+cn == 1360.
    table = list(ripple(parts, refs, points))
    equal = [r for r in table if not r['dcr']]
    assert len(table) == 162 and len(equal) == 54
    audio_limits, _ = audio(parts, refs)
    assert audio_limits['misses'] == 0
    top = peaks(table, True)
    p, n = legs(parts, refs[0][0]['request'])
    w = refs[0][1]
    z = network.harmonic(376000, p, n, w, points[376000])
    v = network.source(376000, 1)*z['winding']*1000
    signs = {}
    for sign in (-1, 0, 1):
        a, b = legs(parts, refs[0][0]['request'], dcr=sign)
        h = network.harmonic(376000, a, b, w, points[376000])
        rev = network.harmonic(376000, b, a, w, points[376000])
        assert abs(h['winding'] + rev['winding']) < 1.e-12
        values = peaks(row for row in table if row['dcr'] == sign)
        signs[str(sign)] = values['winding_mV']
    return dict(id=key, parts=parts, product_uH_nF=lp*cp, audio=audio_limits,
        max_sign_error=check_sign(parts, refs, points),
        hot_1000pF_0p7ohm_376kHz_signed_mVpk=[v.real, v.imag],
        equal_DCR=peaks(equal), all_DCR=top, by_DCR_winding_mV=signs,
        by_Hz={str(f):peaks(row for row in table if row['Hz'] == f) for f in trials.FREQ},
        switch_mismatch=peaks(ripple(parts, refs, points, signs=(0,), skews=(-1, 1))),
        uncrossed=dict(audio=audio(swap(parts), refs)[0],
                       all_DCR=peaks(ripple(swap(parts), refs, points))))


def nearby(mean_factor=1.):
    for a, b, x, c in product(LEVELS, LEVELS, SPLITS, LEVELS):
        lm, cm = 6.5*(1+.004*a*mean_factor), 680*(1+.002*b*mean_factor)
        y = x + .002*c
        data = [lm*(1-x), lm*(1+x), cm*(1+y), cm*(1-y)]
        lp, ln, cp, cn = data
        assert abs((lp*cp-ln*cn)/(lm*cm)-2*(y-x)) < 1e-12
        yield data


def neighborhood(refs, points):
    cases = [r for r, _ in refs]
    rows = list(nearby())
    assert len(rows) == len(set(map(tuple, rows))) == 216
    fitted = spread.bound(cases, np.array(rows), True)
    wide = spread.bound(cases, np.array(list(nearby(2.))), True)
    assert fitted['outside'] == 0 and wide['outside'] > 0
    def samples():
        for parts in rows:
            for r in ripple(parts, refs, points):
                yield dict(r, parts=parts)
    high = peaks(samples(), True)
    return dict(fractions=dict(mean_L=.004, mean_C=.002, split_L=list(SPLITS),
                delta_C_minus_L=[-.002, 0., .002]), sets=len(rows), audio=fitted,
                doubled_means_audio=wide, carrier_spectra=len(rows)*len(refs)*3*3, all_DCR=high)
