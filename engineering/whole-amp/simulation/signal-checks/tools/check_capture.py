"""Read a calibrated, uniformly timed CSV without modifying the original data."""
import argparse
import hashlib
import io
import json
from pathlib import Path

import numpy as np

from signals import check, harmonic_metrics


def analyze(raw, fs, tone, last, band, calibration, filtering, simultaneous=False):
    """Input schema keeps a single channel separate from paired, simultaneous channels."""
    check(all(np.isfinite(n) and n > 0 for n in (fs,tone,band)), "Check units and rates")
    check(isinstance(last,int) and last >= 2 and tone*last <= band < fs/2,
          "Require H2 or higher, certified passband through Hn and room below Nyquist")
    check(calibration.strip() and filtering.strip(), "Calibration and filtering evidence required")
    data = raw.decode('utf-8-sig')
    header = data.splitlines()[0] if data else ''
    paired = header == 'time_s,input_V,output_V'
    check(header == 'time_s,signal_V' or paired, "Use calibrated time_s and signal_V or input_V,output_V")
    check(paired == simultaneous, "Only paired channels with shared timing and skew checked give phase")
    a = np.loadtxt(io.StringIO(data), skiprows=1, delimiter=',', comments=None, ndmin=2)
    check(a.shape[1] == (3 if paired else 2) and len(a) > 1 and np.isfinite(a).all(), "Invalid samples")
    elapsed = (a[:,0]-a[0,0])*fs
    check(np.max(abs(elapsed-np.arange(len(a)))) < 1e-4, "Uneven times or wrong sampling rate")
    check(len(a)*tone/fs >= 2, "Need at least two full periods for this check")
    names = ['input','output'] if paired else ['signal']
    metrics = {}
    for i,name in enumerate(names,1):
        metrics[name] = harmonic_metrics(a[:,i],fs,tone,last)
    record = dict(file_sha256=hashlib.sha256(raw).hexdigest(), units="V, RMS unless stated",
                  calibration_reference=calibration, filter_reference=filtering,
                  verified_passband_Hz=band, time_start_s=float(a[0,0]), frequency_Hz=tone,
                  rectangular_window=True, metrics=metrics, simultaneous=paired,
                  caution="Confirm source purity, steady state, headroom, clock, scale, loading and alias rejection independently. No hardware sign-off.")
    if paired:
        k=metrics["input"]["cycles"]
        ratio=np.fft.rfft(a[:,2])[k]/np.fft.rfft(a[:,1])[k]
        record.update(gain_V_per_V=float(abs(ratio)), phase_out_minus_in_deg=float(np.angle(ratio,deg=True)))
    return record


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file",type=Path)
    p.add_argument("--fs",type=float,required=True,help="verified acquisition samples per second")
    p.add_argument("--tone",type=float,required=True,help="actual coherent tone in Hz")
    p.add_argument("--last",type=int,required=True,help="highest harmonic number")
    p.add_argument("--band",type=float,required=True,help="verified usable analysis passband edge in Hz")
    p.add_argument("--calibration",required=True,help="reference for verified voltage and time calibration")
    p.add_argument("--filtering",required=True,help="reference for verified anti-alias filtering and rate checks")
    p.add_argument("--simultaneous",action="store_true",help="paired channels with common clock, skew and polarity checked")
    args=p.parse_args()
    try:
        print(json.dumps(analyze(args.file.read_bytes(),args.fs,args.tone,args.last,args.band,
                                 args.calibration,args.filtering,args.simultaneous), indent=2,allow_nan=False))
    except (ValueError,OSError) as exc:
        p.error(str(exc))
