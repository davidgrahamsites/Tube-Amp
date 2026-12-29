"""Inspect any recorded interval by elapsed milliseconds or find every valid moving start."""
import argparse
import json
from pathlib import Path

import numpy as np
from assess import OUT, digest, pulse_windows
import intervals
import pulse_heat


def main():
    if not __debug__:
        raise RuntimeError('Enable Python assertions.')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('raw_dir',type=Path)
    ap.add_argument('side',choices=('V5','V6'))
    ap.add_argument('signal',help='For example screen_W, plate_W, cathode_A, feed_W or steering_W.')
    ap.add_argument('span_ms',type=float)
    ap.add_argument('--start-ms',type=float,help='Time from the start of simulation. Omit for every start.')
    opts=ap.parse_args()
    info=json.loads((OUT/'terminals.json').read_text())['drive-220-128']
    path=opts.raw_dir/'drive-terminals-220-128.npz'
    assert digest(path)==info['raw_sha256']
    assert info['model']==pulse_windows.REFERENCE
    for name in ('intervals.py','pulse_heat.py'):
        assert digest(OUT.parent/name)==info['scripts'][name]
    with np.load(path,allow_pickle=False) as data:
        t=data['time']
        e=pulse_heat.signals(data,'a' if opts.side=='V5' else 'b')
        fields=pulse_heat.powers(e,pulse_windows.currents)
    if opts.signal not in fields:
        ap.error('Use one of '+', '.join(fields))
    y=fields[opts.signal]
    span=opts.span_ms/1000.
    if not 0<span<=t[-1]-t[0]+1e-13:
        ap.error('Requested duration is outside the saved span.')
    answer=dict(side=opts.side,signal=opts.signal,raw_sha256=info['raw_sha256'],
                interpolation='Time-weighted linear sample products',hardware_verified=False)
    if opts.start_ms is None:
        answer['exact_width']=intervals.rolling(t,y,span)
        if opts.signal in pulse_heat.LIMITS:
            answer['at_least_width']=intervals.excess(t,y,pulse_heat.LIMITS[opts.signal],
                                                       span,answer['exact_width'])
    else:
        start=opts.start_ms/1000.
        if not t[0]<=start<start+span<=t[-1]+1e-13:
            ap.error('The interval must lie entirely inside the capture.')
        integral=intervals.integral(t,y,start,start+span)
        answer.update(start_s=start,stop_s=start+span,mean=integral/span,signal_seconds=integral)
    print(json.dumps(answer,indent=2,allow_nan=False))


if __name__=='__main__':
    main()
