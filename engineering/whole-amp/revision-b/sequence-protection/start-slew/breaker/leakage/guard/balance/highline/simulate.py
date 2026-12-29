"""One independent cold run. Use the project library in its own Python process."""
import sys
from pathlib import Path
import json
from unittest.mock import patch

import numpy as np

from local_ports import local, MODES

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import boot

sp = boot.sp
E = HERE / 'evidence'
LINES = {108: 60, 132: 60, 198: 75, 242: 75}
TARGETS = ('in','below','rbmid','rb2mid','regin','d','g','g2','s','mid','adj','gref','gref2')
SAVE = ' v(memoryp) v(pthreshold) v(bypass) v(trackp) v(feedpre) v(xpre.in)' \
       ' v(xpre.below) v(xpre.rbmid) v(xpre.rb2mid) v(xpre.adj) v(xpre.d)' \
       ' i(e.xpre.ecopyin) i(e.xpre.ecopybelow)'


def observe(get, mode):
    t = get('time')
    def v(k):
        return get('v('+k+')')
    def a(k):
        return v('xpre.'+k)
    def peak(x):
        return float(np.max(np.abs(x)))
    marker = t > 13.99983
    volt = max(peak(a('in') - (v('feedpre')-v('pre'))), peak(a('below')+v('pre')))
    current = ((a('in')-a('d'))/100 + (a('in')-a('rbmid'))/74850 + (a('in')-a('rb2mid'))/74850)
    adj = (a('adj')-a('below'))/48890
    sense = 1 if mode == 'directflip' else -1
    amps = max(peak(sense*get('i(e.xpre.ecopyin)')-current),
               peak(sense*get('i(e.xpre.ecopybelow)')+adj))
    adj_error = peak(adj + a('adj')/232 - 50e-6*np.clip(a('regin')/3,0,1))
    sig = v('difference')
    ref = v('pthreshold')
    valid = (v('pwindow') > .5)
    rows = []
    for i in range(4):
        start = 13.999854 + 40e-6*i
        ix = valid & (t >= start) & (t < start+5.1e-6)
        if not ix.any():
            continue
        rows.append(dict(start_s=start, count=int(ix.sum()), span_us=float(np.ptp(t[ix])*1e6),
            gap_mV=float(min(ref[ix]-sig[ix])*1000), peak_mV=float(max(sig[ix])*1000),
            threshold_mV=float(min(ref[ix])*1000),
            open_V=float(min(v('screen')[ix]-v('upstream')[ix]))))
    return dict(start_s=t[0], end_s=t[-1], samples=len(t), min_step_s=np.min(np.diff(t)),
        max_step_burst_s=np.max(np.diff(t[marker])) if marker.sum()>1 else None,
        port_error_V=volt,port_error_A=amps,adjust_error_A=adj_error,
        threshold_error_V=peak(ref-np.maximum(.010,.035*v('memoryp'))),
        signal_error_V=peak(sig-v('memoryp')+v('front')), valid=int(valid.sum()), windows=rows)


def run(line, mode='direct', method=11, resolution=0, resistance=None):
    assert line in LINES and mode in MODES and method in (11,12,13)
    resistance = LINES[line] if resistance is None else resistance
    assert resistance in (60,75)
    assert resolution in (0,100,50)
    orig, command, vector = boot.insert, sp.cmd, sp.vector
    cache, logs = {}, {}
    def decorate(deck, params, cold=False):
        d = orig(deck, params, cold)
        if not cold:
            return d
        d = local(d, mode)
        if resolution:
            clock = 'Vresolution markpilot 0 PULSE(0 1 13.999835 200n 200n 200n 800n)'
            assert d.count(clock)==1
            edge = f'{resolution}n '
            d = d.replace(clock,clock.split('200n')[0]+edge*3+f'{4*resolution}n)')
        return d
    def raw(k):
        if k not in cache:
            values = np.asarray(vector(k))
            assert np.isfinite(values).all(), k
            cache[k] = values
        return cache[k]
    def restore(k):
        if k.startswith('v(xpre.'):
            assert k[7:-1] in TARGETS, k
            return raw(k) + raw('v(pre)')
        return raw(k)
    def capture(s):
        if s.startswith('save i(va)'):
            for item in SAVE.split():
                if item not in s.split():
                    s += ' '+item
        val = command(s)
        if s.startswith('tran '):
            logs['command'] = s
            logs['last'] = raw('time')[-6:].tolist()
            if logs['last'][-1] != 14 or np.min(np.diff(raw('time'))) <= 0:
                print(logs,sp.logs[-3:],flush=True)
                raise ValueError('Invalid time axis. Exclude this run.')
            logs['observed'] = observe(raw,mode)
        return val
    with patch.object(boot,'insert',decorate), patch.object(sp,'cmd',capture), patch.object(sp,'vector',restore):
        result = boot.simulate(line, resistance, method,'smooth')
    return dict(line_V=line,mode=mode,method=method,resolution_ns=resolution,**logs,result=result)


if __name__ == '__main__':
    assert __debug__
    line, mode, method, clock = sys.argv[1:5]
    rec = run(int(line),mode,int(method),int(clock))
    print(rec['observed'],flush=True)
    path = E / f'{mode}-{line}-{method}-{clock}.json'
    text = json.dumps(rec,indent=1,allow_nan=False)+'\n'
    if sys.argv[5:] == ['--save']:
        path.write_text(text)
    assert path.read_text() == text
