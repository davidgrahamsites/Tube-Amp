"""FB-344. Spectra, adaptive-time replay and controlled alias experiments."""
import wave

import numpy as np


def check(condition, message):
    if not condition:
        raise ValueError(message)


def real_trace(values):
    x = np.asarray(values, dtype=float)
    check(x.ndim == 1 and len(x) > 1 and np.isfinite(x).all(), "Invalid trace")
    return x


def rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


def lines(x):
    """One-sided RMS lines for a rectangular window, including DC and Nyquist."""
    x = real_trace(x)
    y = np.abs(np.fft.rfft(x)) / len(x)
    y[1:(-1 if len(x) % 2 == 0 else None)] *= np.sqrt(2)
    return y


def harmonic_metrics(x, rate, tone, last):
    check(rate > 2 * tone * last > 0 and last >= 2, "Harmonic at or above Nyquist")
    cycles = len(x) * tone / rate
    check(round(cycles) >= 1 and abs(cycles - round(cycles)) < 1e-8, "Noncoherent record")
    spec = lines(x)
    check(abs(np.linalg.norm(spec) - rms(x)) < 1e-11, "Parseval check failed")
    hs = spec[round(cycles) * np.arange(1, last + 1)]
    check(hs[0] > 1e-12, "No usable fundamental")
    return dict(N=len(x), fs_Hz=rate, cycles=round(cycles), df_Hz=rate/len(x),
                DC=float(np.mean(x)), rms=rms(x), AC_rms=rms(x-np.mean(x)),
                fundamental_rms=float(hs[0]), harmonics_rms=hs.tolist(),
                last_harmonic=last, THD_pct=float(100*np.linalg.norm(hs[1:])/hs[0]))


def inspect_tone(source):
    with wave.open(str(source)) as f:
        fs, count = f.getframerate(), f.getnframes()
        check((fs, count, f.getnchannels(), f.getsampwidth(), f.getcomptype()) ==
              (24000, 60*24000, 1, 2, "NONE"), "Unexpected Mable WAV header")
        raw = np.frombuffer(f.readframes(count), dtype="<i2")
    check(len(raw) == count and raw[0] == raw[-1] == 0, "Missing frames or fade")
    phase = np.arange(24) * (2*np.pi/24)
    wanted = np.tile(np.rint(16384*np.sin(phase)), count//24)
    fade = (1-np.cos(np.linspace(0, np.pi, 480)))/2
    wanted[:480] = np.rint(wanted[:480]*fade)
    wanted[-480:] = np.rint(wanted[-480:]*fade[::-1])
    check(np.array_equal(raw, wanted), "Tone level, cycle or fade changed")
    x = raw[30*fs:31*fs].astype(float) / 32768
    m = harmonic_metrics(x, fs, 1000, 11)
    check(abs(m['fundamental_rms'] - 0.5/np.sqrt(2)) < 1/32768, "Tone amplitude")
    check(np.argmax(lines(x)) == 1000, "Wrong test frequency")
    width = 8
    avg = np.convolve(x, np.ones(width)/width, mode="full")
    gain = np.sin(np.pi*1000*width/fs)/(width*np.sin(np.pi*1000/fs))
    use = slice(24, fs)
    k = (fs-24)//24
    ratio = np.fft.rfft(avg[use])[k] / np.fft.rfft(x[use])[k]
    delay_samples = -np.angle(ratio)*fs/(2*np.pi*1000)
    check(abs(abs(ratio)-gain) < 1e-12 and abs(delay_samples-3.5) < 1e-10, "Average error")
    return dict(units="digital full-scale peak = 1", frames=count, duration_s=count/fs,
                fade_each_end_s=480/fs, window_s=[30,31], peak=float(np.max(abs(x))), **m,
                average=dict(length=width, gain=float(gain), gain_dB=float(20*np.log10(gain)),
                             delay_samples=float(delay_samples), delay_us=float(1e6*delay_samples/fs)))


def weighted_power(t, y):
    """Trapezoidal integral of instantaneous watts on the original time axis."""
    t, y = real_trace(t), real_trace(y)
    check(len(t) == len(y) and np.all(np.diff(t) > 0), "Invalid solver timestamps")
    watts = y*y / 8
    return float(np.sum((watts[1:]+watts[:-1])*np.diff(t)/2)/(t[-1]-t[0]))


def replay(folder, case):
    # Same 8 ohm historical fixture and 1 kHz stimulus as simulate_stress.py.
    name = case["case"]
    deck = (folder / (name + ".cir")).read_text()
    check("RLOAD SPEAKER 0 8\n" in deck and " 1000)" in deck, "Check fixture identity")
    table = np.loadtxt(folder / (name + ".csv"), delimiter=",", skiprows=1)
    t, v = table[:, 0], table[:, 1]
    check(len(t) == case["sample_count"] and t[0] < .03 and abs(t[-1]-.04)<1e-12, "Coverage")
    start = int(np.searchsorted(t, .03))-1
    hist = weighted_power(t[start:], v[start:])
    check(abs(hist-case["output_W"]) < 1e-9, "Published result not reproduced")
    # Keep exactly ten periods. Interpolate the start once. Omit the right FFT endpoint.
    use = t > .03
    ti = np.r_[.03, t[use]]
    vi = np.r_[np.interp(.03,t,v), v[use]]
    ref = weighted_power(ti, vi)
    runs = []
    for rate in (200000,400000):
        grid = .03 + np.arange(rate//100) / rate
        y = np.interp(grid, t, v)
        m = harmonic_metrics(y, rate, 1000, 10)
        runs.append(dict(**m, power_W=rms(y)**2 / 8))
    a,b = runs
    check(abs(a['THD_pct']-b['THD_pct']) < .002, "Harmonic estimate changed with grid")
    check(abs(a['fundamental_rms']/b['fundamental_rms']-1) < .0001, "Fundamental changed")
    check(max(abs(run['power_W']/ref-1) for run in runs) < .0005, "Interpolation bias")
    naive = float(np.mean(v[start:]**2)/8)
    return dict(case=name, units="volts at SPEAKER into 8 ohms", input_rows=len(t),
                dt_min_us=float(np.min(np.diff(t))*1e6), dt_max_us=float(np.max(np.diff(t))*1e6),
                historical_interval_s=[float(t[start]),float(t[-1])], published_W=case["output_W"],
                reproduced_W=hist, wrong_equal_weight_W=naive, equal_weight_error_pct=100*(naive/hist-1),
                clipped_interval_s=[.03,.04], exact_window_trapezoid_W=ref, grids=runs)


def alias_experiment(arrays):
    factors = (48000, 96000, 192000)
    n = np.arange(11)
    zeros = 3*np.sin(np.pi*n)+2*np.sin(5*np.pi*n)
    check(np.max(np.abs(zeros)) < 1e-12, "Lab 2 boundary check")
    # One second of steady state would give the same coherent line levels.
    fs = 192000
    f = 15000
    margin, size = 512, fs // 10
    t = np.arange(-margin, size+margin)/fs
    x = np.sin(2*np.pi*f*t) + .1*np.sin(2*np.pi*3*f*t)
    ways = []
    for rate in factors:
        y = x[margin:margin+size:fs//rate]
        spec = lines(y)
        folded = abs(3*f-rate*round(3*f/rate))
        bins = np.argsort(spec)[-2:][::-1]
        observed = (bins*rate/len(y)).tolist()
        check(observed == [f,folded], "Alias peak")
        check(abs(spec[bins[1]]/spec[bins[0]]-0.1)<1e-10, "Alias magnitude")
        ways.append(dict(fs_Hz=rate, N=len(y), lines_Hz=observed, rms=spec[bins].tolist()))
    # Windowed-sinc low-pass, before decimating by 4. Exclude both filter edges.
    c = np.arange(-128,129)
    fc = 21000
    h = 2*fc/fs * np.sinc(2*fc/fs*c) * np.kaiser(len(c),9)
    h /= h.sum()
    out = np.convolve(x,h,mode="full")
    first = margin+128
    filtered = out[first:first+size:4]
    spec = lines(filtered)
    db = float(20*np.log10(spec[300]/spec[1500]))
    check(abs(np.sqrt(2)*spec[1500]-1)<1e-4 and db < -80, "Pre-filter check")
    arrays.update(alias_input_with_margins=x, fir_coeff=h, alias_filtered_48k=filtered)
    return dict(zero_max_abs=float(np.max(abs(zeros))), input_peak=[1,.1], duration_s=size/fs,
                cases=ways, filter=dict(window="Kaiser beta 9", cutoff_Hz=fc, taps=len(h),
                delay_input_samples=128, extra_each_end_samples=margin, fs_out_Hz=48000,
                carrier_rms=float(spec[1500]), spur_3k_dBc=db))
