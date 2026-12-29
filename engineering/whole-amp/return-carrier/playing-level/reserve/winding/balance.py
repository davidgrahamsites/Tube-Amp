"""Bound the conditional 20 kHz balance point using two loads and cold trim."""
from network import BASE, TRIAL, OLD, TAP, PULSES, set_wiper, net, k


def single(data, case, bank, ratio):
    trim = set_wiper(data, case, bank, ratio)
    deck = net(data, case, bank, ratio, trim, 'held')
    c9, = [x for x in deck.splitlines() if x.startswith('Ccar_C9 ')]
    value = float(c9.split()[-1].rstrip('p'))
    assert c9.endswith('p') and value > 0
    sp = k.sp
    sp.logs.clear()
    sp.load(deck)
    try:
        sp.cmd('op')
        sp.cmd('save v(pedal) v(fx_return)')
        sp.cmd('ac lin 1 20000 20000')
        assert abs(sp.vector('frequency')[0]-20000) < 1e-8
        assert abs(sp.vector('v(pedal)')[0]-1) < 1e-8
        gain = abs(sp.vector('v(fx_return)')[0])
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    assert 80 < gain < 125
    return dict(case=case, trim_ohm=trim, held_C9_pF=value, deck=k.fingerprint(deck),
                held_20k_per_source_V=gain)


def solve(data):
    control = {q: single(data, q, OLD, BASE) for q in TAP}
    previous = {q:k.read(PULSES[q])['fund_Vpk'] for q in TAP}
    lo, hi = k.LIMITS['20000']
    tried = {}
    def trial(tenths):
        if tenths not in tried:
            bank = tenths/10
            ports = []
            for q in TAP:
                result = single(data, q, bank, TRIAL)
                scale = result['held_20k_per_source_V']/control[q]['held_20k_per_source_V']
                estimate = [scale*x for x in previous[q]]
                ports.append(dict(result, scale=scale, estimated_Vpk=estimate))
            low = min(p['estimated_Vpk'][i] for p in ports for i in range(5))-lo
            high = hi-max(p['estimated_Vpk'][i] for p in ports for i in range(5))
            tried[tenths] = dict(Cg_pF=bank, estimates=ports, lower_margin_V=low,
                upper_margin_V=high, min_margin_V=min(low,high), difference_V=low-high)
            print('Conditional bank',bank,'pF. Lower and upper',round(low,5),round(high,5),flush=True)
        return tried[tenths]
    a, b = 7400, 7800
    assert trial(a)['difference_V'] > 0 > trial(b)['difference_V']
    while b-a > 1:
        middle = (a+b)//2
        if trial(middle)['difference_V'] > 0:
            a = middle
        else:
            b = middle
    rows = [tried[i] for i in sorted(tried)]
    assert all(x['lower_margin_V'] > y['lower_margin_V'] and
               x['upper_margin_V'] < y['upper_margin_V'] for x,y in zip(rows,rows[1:]))
    best = max((trial(a),trial(b)),key=lambda row:row['min_margin_V'])
    assert all(item['min_margin_V'] <= best['min_margin_V'] for item in rows)
    return dict(anchors=control, tested=rows, bracket_pF=[a/10,b/10], choice=best)
