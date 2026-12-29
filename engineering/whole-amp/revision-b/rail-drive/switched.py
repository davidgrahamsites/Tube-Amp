"""Replay one pair of 15.75 V ramps with its own nonlinear fixture. Keep moments only."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import resource
import numpy as np
import pulse_case as cmd
from pulse_case import HERE, h, meter, read, sha


def prep(work,key,drive,freq):
    data=read(cmd.target(key,drive))
    m,deck=cmd.deck_for(work,key,drive)
    assert data["case"]==key and data["drive"]==drive and data["rail_V"]==cmd.RAIL
    assert data["stamp"]==cmd.stamp() and m["fixture"]==data["source"]
    assert not data["release"] and not data["hardware_verified"]
    q=data["command"][str(freq)]
    w=np.asarray(q["samples_V"])
    d,samples,gain,u,area=cmd.pulses(deck,w,freq)
    assert area==q["area_error_V"] and h.rm.fixture_hash(d)==q["deck"]
    return m,d,samples,gain,u


def output(key,drive,freq):
    assert key in cmd.CODES and drive in cmd.PEAK and freq in cmd.FREQ
    return HERE/f"pulse-{key}-{drive}-{freq}.json"


def stamp(key,drive):
    return {**cmd.stamp(),**{p.name:sha(p) for p in (Path(__file__),HERE/"integrate.py",cmd.target(key,drive))}}


def solve(work,key,drive,freq):
    m,d,samples,gain,u=prep(work,key,drive,freq)
    print("switched.py pulse",key,drive,freq,h.rm.fixture_hash(d)[:15],flush=True)
    t,w=h.capture(d,5000,18)
    error=float(max(abs(gain*np.interp(samples,t,w["signal"])-u)))
    assert min(w["srcp"])>=-1e-8 and max(w["srcp"])<=cmd.RAIL+1.e-8
    assert min(w["srcn"])>=-1e-8 and max(w["srcn"])<=cmd.RAIL+1.e-8
    print("switched.py sample error V",error,flush=True)
    from integrate import integrate
    r=meter.window(t,w,m["request"],d)
    a=integrate(meter,d,t,w,cmd.RAIL)
    assert abs(a[5,6]*cmd.RAIL-r["watts"]["output_W"])<1.e-8
    for i,f in enumerate(("L1","L2","low","C17","C18")):
        assert abs(a[i,i]-r["channels"][f]["rms_A"]**2)<1.e-8
    trace=sha256(t.tobytes())
    for name in sorted(w):trace.update(w[name].tobytes())
    return dict(case=key,drive=drive,rail_V=cmd.RAIL,pedal_Vpk=cmd.PEAK[drive],carrier_kHz=freq,
        stamp=stamp(key,drive),source=m["fixture"],fixture=h.rm.fixture_hash(d),
        trace=trace.hexdigest(),samples=len(t),sample_error_V=error,
        shot_cycles=18,window=[14,18],max_step_ns=10,reading=r,second=a.tolist(),
        release=False,hardware_verified=False)


if __name__=="__main__":
    assert __debug__
    root,key,drive,freq=sys.argv[1:]
    k=int(freq)
    path=output(key,drive,k)
    if path.exists():raise SystemExit("Examine existing record first.")
    data=solve(Path(root),key,drive,k)
    print("switched.py",data["reading"]["watts"],resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1024**2,"MiB")
    path.write_text(json.dumps(data,allow_nan=False,indent=1)+"\n")
