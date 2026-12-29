"""Independent electrical checks and cost audit. No I/O to instruments."""
from decimal import Decimal
from math import isclose, sqrt
from pathlib import Path
import csv

BANKS = ([12]*6+[16]*2, [8]*5, [6]*6+[8]*2)
SETTINGS = {16: (0,), 8: (0, 1), 4: (0, 1, 2)}
WATTS = 200

def parallel(strings):
    return 1 / sum(1 / (10*n) for n in strings)

def high_part(strings, i, low, high):
    """At fixed total power, maximize one part while holding other strings high.
    Each string has at least six parts so the target remains below its
    neighbors' series resistance. Its power increases with its resistance.
    """
    series = high + (strings[i]-1)*low
    other_g = sum(1/(high*n) for j,n in enumerate(strings) if j != i)
    return WATTS * high / (series + series*series*other_g)

def check():
    assert [sum(b) for b in BANKS] == [104,40,52]
    assert all(isclose(parallel(b), r) for b,r in zip(BANKS,(16,16,8)))
    assert isclose(parallel(BANKS[0]+BANKS[2]), 16/3)
    for target, enabled in SETTINGS.items():
        strings = [n for b in enabled for n in BANKS[b]]
        r = parallel(strings)
        assert isclose(r, target)
        volts = sqrt(WATTS*r)
        amps = volts/r
        sharing = [round(volts**2/parallel(b),4) if i in enabled else 0 for i,b in enumerate(BANKS)]
        assert sharing == {16:[200,0,0],8:[100,100,0],4:[50,50,100]}[target]
        peaks = [max(high_part(strings,i,lo,hi) for i in range(len(strings)))
                 for lo, hi in [(10,10),(9.5,10.5),(9.5*0.97,10.5*1.03)]]
        assert round(peaks[1],3)=={16:2.634,8:2.948,4:2.607}[target]
        faults = []
        for i,n in enumerate(strings):
            others = strings[:i]+strings[i+1:]
            faults.append((parallel(others), parallel(others+[n-1]), volts**2/(10*(n-1)**2)))
        print(f'{target} ohm: {volts:.3f} V rms, {amps:.3f} A rms, {sharing} W, hottest W nominal/cold/sensitivity',*[round(x,4) for x in peaks])
        print('single faults, nominal voltage: highest R open, lowest R short, highest survivor W after short', round(max(x[0] for x in faults),4),round(min(x[1] for x in faults),4), round(max(x[2] for x in faults),4))
    print('ideal CFM at 15 K air rise',round(WATTS*2118.88/(1.2*1005*15),2))
    print('fixed voltage at -5%',round(WATTS/.95,2),'W')
    print('true 200 W peak limits at cold corners',round(sqrt(2*WATTS*16*1.05),3),'V',round(sqrt(2*WATTS/(4*.95)),3),'A')

def costs():
    with Path(__file__).with_name('parts.csv').open(encoding='utf-8-sig') as f:
        items = list(csv.DictReader(f))
    assert len({x['id'] for x in items}) == len(items)
    for group in ('reference','estimate','all'):
        subset = [x for x in items if group in ('all',x['basis'])]
        totals = [sum(Decimal(x['qty'])*Decimal(x[key]) for x in subset)
                  for key in ('unit_low_CNY','unit_high_CNY')]
        assert totals[0]<=totals[1]
        if group == 'reference':
            assert totals == [Decimal('523.70')]*2
        print(group,*totals)

if __name__ == '__main__':
    check()
    costs()
