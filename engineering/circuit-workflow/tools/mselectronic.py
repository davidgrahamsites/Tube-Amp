#!/usr/bin/env python3
"""Verify the four source locations and reproduce the illustrative calculations."""
from hashlib import sha256
import json
from math import isclose, log, log10, pi, sqrt
from pathlib import Path
import re

HERE = Path(__file__).resolve().parents[1]
SOURCE = HERE.parents[1] / "sources/mselectronic/manifest.json"
OUT = HERE / "evidence/mselectronic.json"


def audit():
    source = json.loads(SOURCE.read_text())
    videos = source["videos"]
    assert [v["id"] for v in videos] == [
        "hQ2zo---rXQ", "AHtJ9abMlQA", "BcVBIV_htgI", "IJVqrKRwrmM"]
    chapters = events = frames = 0
    for video in videos:
        assert video["url"] == "https://www.youtube.com/watch?v=" + video["id"]
        end = video["duration_s"]
        starts = video["chapter_starts_s"]
        rows = video["samples"]
        tt = [r["s"] for r in rows]
        assert tt == sorted(set(tt)) and tt[0] >= 0 and tt[-1] < end
        assert starts[0] == 0 and starts == sorted(set(starts))
        for t1, t2 in zip(starts, starts[1:] + [end]):
            assert any(t1 <= t < t2 for t in tt)
        track = video["en_orig_json3"]
        assert 0 <= track["first_start_ms"] < 1000
        assert 0 < end - track["last_start_ms"] / 1000 < 5
        assert all(re.fullmatch("[0-9a-f]{64}", r["sha256"]) for r in rows + [track])
        events += track["nonempty_events"]
        chapters += len(starts)
        frames += len(rows)
    assert (chapters, frames, events) == (45, 80, 952)
    return dict(manifest_sha256=sha256(SOURCE.read_bytes()).hexdigest(),
                chapters=chapters, videos=len(videos), frames=frames,
                nonempty_caption_events=events, seconds=sum(v["duration_s"] for v in videos))


def meter():
    r, c, m = 5000., 330e-9, 10e6
    tau = c / (1/r + 1/m)
    k = m/(r+m)
    loaded = (4 + 2*30e-6) * k
    # Check by node current, independent of divider form.
    assert isclose((4.00006-loaded)/r, loaded/m, rel_tol=1e-9)
    assert round(loaded, 5) == 3.99806
    return dict(ideal_V=4., first_example_V=4 + 2*.002, precision_no_load_V=4.00006,
                no_offset_loaded_V=4*k, precision_loaded_V=loaded,
                residual_against_target_mV=(loaded-4)*1000,
                pole_unloaded_Hz=1/(2*pi*r*c), pole_loaded_Hz=1/(2*pi*tau),
                tau_s=tau, one_percent_settle_s=tau*log(100),
                integrator_initial_drift_V_per_s=-.1/(100e3*100e-9))


def flyback():
    # Illustrative normalized comparisons only. The series voltage opposes coil current.
    def decay(clamp):
        # Start from steady 5 V drive, stop at 10% of original current.
        return log((5 + clamp)/(.5 + clamp))
    low, higher = decay(.7), decay(10.7)
    assert 0 < higher < low
    return dict(simple_collector_V=5+.7, illustrative_higher_collector_V=5+10.7,
                diode_decay_in_L_over_R=low, series_decay_in_L_over_R=higher,
                parallel_ideal_decay_in_L_over_R=decay(min(.7,10.7)),
                threshold_fraction=.1, physical_release_time_s=None)


def highpass():
    r1, r2, c, k = 620e3, 91e3, 15e-6, 1 + 180/20
    a, b = r1*r2*c*c, (2*r1 + (1-k)*r2)*c
    def gain(f):
        s = 2j*pi*f
        g = k*a*s*s/(1+b*s+a*s*s)
        # Solve at the two capacitor nodes. Set input to 1 V.
        x = (1 + 1/(s*c*r2))  # junction voltage divided by noninverting input
        node = s*c/(s*c*(2*x-1)+(x-k)/r1)
        assert abs(g-k*node) < 1e-10
        return abs(g)
    lo, hi = .001, 1.
    for _ in range(60):
        mid = (lo+hi)/2
        if gain(mid) < k/sqrt(2):
            lo = mid
        else:
            hi = mid
    assert isclose(gain(mid), k/sqrt(2), rel_tol=1e-9)
    assert .058 < mid < .060 and abs(gain(60)-10) < 1e-4
    return dict(a_s2=a, b_s=b, pole_Hz=1/(2*pi*sqrt(a)), Q=sqrt(a)/b,
                relative_half_power_Hz=mid, ideal_gain_at_60_mHz=gain(.06),
                ideal_gain_at_60_Hz=gain(60), display_gain=1.44/.204,
                display_to_ideal_pct=100*((1.44/.204)/gain(.06)-1),
                total_gain=28.2/.020, total_dB=20*log10(28.2/.020),
                centered_ideal_rail_gap_V=15-28.2/2)


def converter():
    levels = [1.5-i*1e-6*100e3 for i in (0, 2, 4, 6)]
    assert [round(v,1) for v in levels] == [1.5, 1.3, 1.1, .9]
    return dict(current_uA=[0,2,4,6], output_V=levels,
                ideal_2uA_1Mohm_V=1.5-2e-6*1e6, adc_step_V=3/2**12,
                independent_noise_multiplier_2048=1/sqrt(2048),
                fixed_error_multiplier_2048=1.)


if __name__ == "__main__":
    result = dict(scope="Illustrations only. No instrument or amplifier input.",
                  coverage=audit(), meter=meter(), relay=flyback(),
                  highpass=highpass(), converter=converter())
    OUT.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(OUT)
