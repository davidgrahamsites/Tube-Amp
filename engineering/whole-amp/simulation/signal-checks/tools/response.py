"""FB-344. Ideal CB-496 follower and isolated tests of linear convolution."""
import numpy as np

from signals import check, real_trace, rms


def convolve(x, h):
    x, h = real_trace(x), real_trace(h)
    size = len(x) + len(h) - 1
    padded = 1 << (size-1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, padded) * np.fft.rfft(h, padded), padded)[:size]


def poles_and_weights():
    # CB-496, no transformer. The 2.2 uF input blocks DC. Hold MID at AC ground.
    # H(s) = s / D(s). Partial fractions of H(s)/s give step weights.
    s = np.poly1d([1.,0.])
    r1, r2, cf, cs = 5490, 10000, 1.5e-9, 820e-12
    z = s * 43200 + 1/2.2e-6
    pad = 1 + s*cs*(r1+r2) + s**2*r1*r2*cs*cf
    admittance = s*cs*(1+s*r2*cf)
    d = pad*(s+z/5110) + z*admittance
    poles = d.r
    check(np.all(poles.real < 0), "Unstable filter")
    return d, poles, 1 / np.polyder(d)(poles)


def finite_response(poles, weights, fs, count, f):
    # A unit pulse lasts one sample. Sum the finite geometric series at f.
    a = 2j*np.pi*f
    q = (poles-a)/fs
    held = np.exp(-a/fs) * np.sum(weights*np.expm1(poles/fs)*np.expm1(q*count)/np.expm1(q))
    # For a steady sine, remove only the known baseband hold term.
    hold = np.sinc(f/fs) * np.exp(-a/(2*fs))
    return held, held / hold


def run_filter(saved, arrays):
    check(saved['checkpoint']=='CB-496' and not saved['hardware_verified'], "Check reference")
    d, poles, weights = poles_and_weights()
    rows = []
    for fs in (48000, 96000, 192000, 384000):
        for ref in saved['readings']:
            f = ref['frequency_Hz']
            raw, corrected = finite_response(poles, weights, fs, fs*2, f)
            s = 2j*np.pi*f
            direct = s/d(s)
            check(abs(1000*abs(direct)-ref['ideal_follower_mVrms']) < 1e-8, "CB-496 ideal")
            row = dict(fs_Hz=fs, frequency_Hz=f, held_mVrms=float(1000*abs(raw)),
                       held_deg=float(np.angle(raw,deg=True)),
                       magnitude_mVrms=float(1000*abs(corrected)), phase_deg=float(np.angle(corrected,deg=True)),
                       ideal_error_dB=float(20*np.log10(abs(corrected/direct))),
                       ideal_error_deg=float(np.angle(corrected/direct,deg=True)),
                       saved_mVrms=ref["output_AC_mVrms"], saved_deg=ref["phase_deg"],
                       model_delta_dB=float(20*np.log10(1000*abs(corrected)/ref["output_AC_mVrms"])),
                       model_delta_deg=float(np.angle(corrected,deg=True)-ref["phase_deg"]))
            rows.append(row)
    check([r["frequency_Hz"] for r in rows[-3:]]==[82.4,1000,10000], "Frequency set")
    for lo,hi in zip(rows[-6:-3],rows[-3:],strict=True):
        check(abs(hi["ideal_error_dB"]) < .001 and abs(hi["ideal_error_deg"]) < .01, "Ideal limit")
        check(abs(hi["model_delta_dB"]) < .05 and abs(hi["model_delta_deg"]) < .25, "AC limit")
        check(abs(hi["ideal_error_dB"]-lo["ideal_error_dB"]) < .002 and
              abs(hi["ideal_error_deg"]-lo["ideal_error_deg"]) < .01, "Grid refinement")
    # Keep a complete 192 ksample/s pulse response and convolved test record.
    fs = 192000
    time = np.arange(2*fs)/fs
    h = np.zeros(len(time)+1)
    for p,c in zip(poles,weights,strict=True):
        h[1:] += (c*np.expm1(p/fs)*np.exp(p*time)).real
    check(abs(h.sum()) < 1e-8, "Unfinished DC tail")
    for row in rows[-6:-3]:
        f = row['frequency_Hz']
        spectrum = np.sum(h[1:]*np.exp(-2j*np.pi*f*(time+1/fs)))
        ref = finite_response(poles,weights,fs,len(h)-1,f)[0]
        check(abs(spectrum-ref) < 1e-11, "Impulse DTFT")
    # Separate test stimulus. The signal is zero before the first sample and after the last.
    t = time[:fs//100]
    x = np.sqrt(2)*np.sin(2*np.pi*1000*t) + .1*np.sin(2*np.pi*10000*t)
    y = convolve(x,h)
    state = np.zeros(len(poles),dtype=complex)
    step = np.exp(poles/fs)
    drive = weights*np.expm1(poles/fs)
    expected = [0.]
    for v in x:
        state = state*step + drive*v
        expected.append(float(state.sum().real))
    diff = float(np.max(np.abs(y[:len(expected)]-expected)))
    check(diff < 1e-11 and np.max(np.abs(y[-fs//100:])) < 1e-8, "Pulse replay or tail")
    arrays.update(filter_input_V=x, filter_h=h, filter_output_V=y)
    return dict(scope="Ideal follower, AC deviations only, MID fixed. No winding, output coupling or driver.",
                input_Vrms_for_table=1, table=rows, polynomial_descending=d.c.tolist(),
                poles_per_s=[[float(p.real),float(p.imag)] for p in poles],
                burst=dict(rate_Hz=fs, input_samples=len(x), response_samples=len(h), total_samples=len(y),
                           duration_s=len(x)/fs, input_peak_V=[float(np.sqrt(2)),.1], tones_Hz=[1000,10000],
                           peak_out_V=float(np.max(np.abs(y))), recurrence_max_error_V=diff,
                           residual_DC_gain=float(h.sum()), last_10ms_peak_V=float(np.max(abs(y[-fs//100:])))))


def wet_example(arrays):
    # Signed taps are a software fixture. They carry no M8 tank parameters.
    t = np.arange(480)/24000
    x = np.hanning(len(t)) * (np.sin(2*np.pi*400*t)+.4*np.sin(2*np.pi*1100*t))
    h = np.zeros(361)
    h[120], h[360] = .6, -.25
    wet = convolve(x,h)
    dry = np.pad(x,(0,len(h)-1))
    expect = np.zeros_like(wet)
    expect[120:120+len(x)] = .6*x
    expect[360:] -= .25*x
    mixed = dry+wet
    err = float(np.max(abs(wet-expect)))
    check(len(wet) == 840 and err < 1e-12 and np.max(abs(mixed[:120]-x[:120])) < 1e-12,
          "Wet polarity, delay, dry duplication or circular wrap")
    delayed = convolve(np.r_[np.zeros(37),.5*x], h)
    check(np.max(abs(delayed - np.r_[np.zeros(37),.5*wet])) < 1e-12, "Shift and gain")
    failure = rms(np.clip(wet,-.25,.25)-wet)
    check(failure > .01, "Failed to detect clipping")
    arrays.update(wet_input=x, wet_taps=h, wet_only=wet, dry_plus_wet=mixed)
    return dict(scope="Synthetic two-tap check, no tank data", fs_Hz=24000, taps=[[120,.6],[360,-.25]],
                input_samples=len(x), impulse_samples=len(h), output_samples=len(wet),
                max_error=err, delayed_samples=37, shifted_scale=.5,
                clipped_limit=.25, clipped_rms_error=failure)
