"""Cover a complete mains cycle with the unaltered pilot waveforms."""
import sys
from pathlib import Path
from decimal import Decimal

DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DIR.parent))
import simulate as fixture
from simulate import np, json, patch

N = 504
FIRST = 13.97984


def earlier(deck, mode):
    for before in ('13.9998475','13.999854','13.999844','13.999835'):
        assert deck.count(before) == 1
        deck = deck.replace(before, str(Decimal(before)-Decimal('.020')))
    return ports(deck, mode)


ports = fixture.local
observe = fixture.observe


def record(get, mode):
    a = observe(get, mode)
    t = get('time')
    mask = t > FIRST
    t = t[mask]
    def v(key):
        return get('v('+key+')')[mask]
    lifted = v('screen') - v('upstream')
    period = np.floor((t-FIRST)/40e-6).astype(int)
    chosen = (v('pwindow') > .5)
    signal = v('difference')
    gap = v('pthreshold')-signal
    tr = t-FIRST-period*40e-6
    returned = (tr>32e-6) & (tr<37e-6)
    def groups(valid):
        lower, upper = np.flatnonzero(np.diff(np.r_[False,valid,False])).reshape(-1,2).T
        assert len(lower) == N and (period[lower] == np.arange(N)).all()
        assert np.all(period[lower] == period[upper-1])
        return dict(count=len(lower), min_samples=int(min(upper-lower)),
                    min_width_us=float(min(t[upper-1]-t[lower])*1e6))
    a['train'] = dict(start_s=FIRST, duration_ms=(14-FIRST)*1000, max_step_ns=float(max(np.diff(t))*1e9),
                      open=groups(chosen), closed=groups(returned),
                      open_min_V=float(min(lifted[chosen])), closed_max_V=float(max(abs(lifted[returned]))),
                      peak_mV=float(max(signal[chosen])*1000), gap_mV=float(min(gap[chosen])*1000),
                      worst_period=int(period[chosen][np.argmin(gap[chosen])])+1,
                      worst_time_s=float(t[chosen][np.argmin(gap[chosen])]),
                      pre_pp_mV=float(np.ptp(v('pre'))*1000), max_confirm=float(max(v('confirm'))),
                      min_regulator_V=float(min(v('xpre.regin'))))
    return a


def run(v):
    with patch.object(fixture,'local',earlier),patch.object(fixture,'observe',record):
        return fixture.run(v)


if __name__ == '__main__':
    assert __debug__
    line = int(sys.argv[1])
    data = run(line)
    p = DIR/'evidence'/f'train-{line}.json'
    text = json.dumps(data,indent=1,allow_nan=False)+'\n'
    if sys.argv[2:] == ['--save']:
        p.write_text(text)
    assert p.read_text() == text
    print(data['observed']['train'])
