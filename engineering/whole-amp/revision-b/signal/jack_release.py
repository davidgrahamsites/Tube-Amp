"""Separate J4 insertion, fixed mute, gain recovery, and the act of releasing the shunts."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import jack
import return_model as rm

E=rm.m.OUT


def change(d,offset,delay,ramp,before):
    mode="hold receivers" if before else "both receivers"
    deck=jack.build(d,mode,offset,"insert")
    for suffix in ("","B20"):
        source=f"Vctl13{suffix} cmd13{suffix} island13{suffix} "
        begin="0 0" if before else "0 -18 100u -18 100.1u 0"
        initial="0" if before else "PWL(0 -18 100u -18 100.1u 0 1750u 0 1750.1u -18)"
        new=f"PWL({begin} {delay:g}u 0 {delay+ramp:.9g}u -18)"
        assert deck.count(source+initial)==1,(source,initial)
        deck=deck.replace(source+initial,source+new)
    return deck


def simulate(deck,offset,delay,ramp,before,step):
    end=delay+ramp+5000
    sp=rm.m.sp
    sp.load(deck)
    names=("speaker","fx_return","low","pi_g1","tip","ret13","ret13b20")
    try:
        sp.cmd("option itl4=500 method=gear maxord=2")
        sp.cmd("save "+" ".join("v("+n+")" for n in names))
        sp.cmd(f"tran {step}u {end}u 0 {step}u")
        t=np.array(sp.vector("time"))*1e6
        assert t[-1]>=end-1e-4 and np.all(np.diff(t)>0),sp.logs[-4:]
        assert max(np.diff(t))<=step*1.001
        signals={n:np.array(sp.vector("v("+n+")")) for n in names}
        assert all(np.isfinite(v).all() for v in signals.values())
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")
    initial={k:np.interp(90,t,v) for k,v in signals.items()}
    def capture(start,stop):
        grid=np.r_[start,t[(t>start)&(t<stop)],stop]
        diff={k:np.interp(grid,t,v)-initial[k] for k,v in signals.items()}
        peak={k:float(max(abs(v))) for k,v in diff.items()}
        z=diff["speaker"]
        i=np.argmax(abs(z))
        return dict(speaker_V=peak["speaker"],excursion_us=grid[i],signed_V=z[i],
                    speaker_J=np.trapezoid(z**2/8,grid*1e-6),JR1_V=peak["fx_return"],
                    tip_V=peak["tip"],PI_V=peak["pi_g1"],low_V=peak["low"],
                    return_A=[peak[n]/.47 for n in ("ret13","ret13b20")])
    return dict(input_mV=offset,held_at_start=before,delay_us=delay,ramp_us=ramp,step_us=step,
        end_us=end,samples=len(t),deck=rm.fixture_hash(deck),
        before=capture(100,delay),after=capture(delay,end),tail=capture(end-1000,end),
        compare=capture(100,5000),initial=initial,at_release={k:np.interp(delay,t,v)-initial[k]
            for k,v in signals.items()})


def cases():
    # Preserve the earlier time origin. Use a fixed response window after the end of each ramp.
    yield 10,1750,.1,True,.5
    yield 10,1750,1000,True,1
    yield 10,10000,1000,True,1
    yield 10,30000,1000,True,1
    yield 10,100000,1000,True,2
    for delay in (1750,10000,30000):
        for slope in (.1,5000):
            if delay==1750 and slope==.1:
                continue
            yield 10,delay,slope,True,1
    for offset in (0,-10):
        yield offset,1750,1000,True,1
        yield offset,30000,1000,True,1
    yield 10,1750,1000,False,1
    yield 10,30000,1000,False,1
    yield 10,1750,1000,True,.25
    yield 10,30000,1000,True,.25
    yield 10,100000,1000,True,.5


def run(folder,span):
    d,leg,rms=rm.make(rm.original(folder))
    orig=json.loads((E/"jack.json").read_text())
    assert abs(orig["leg_ohm"]-leg)<1e-5 and abs(orig["source_Vrms"]-rms)<1e-6
    assert rm.fixture_hash(change(d,10,1750,.1,False))==orig["rows"][3]["deck"]
    out=[]
    for i,test in enumerate(cases()):
        if span and i not in span:
            continue
        deck=change(d,*test[:-1])
        key=sha256((rm.fixture_hash(deck)+str(test)+sha256(Path(__file__).read_bytes()).hexdigest()).encode()).hexdigest()
        cache=folder/f"release-j4-{i}.json"
        if cache.exists() and json.loads(cache.read_text())["key"]==key:
            row=json.loads(cache.read_text())
        else:
            print("run",i,test,flush=True)
            row=dict(key=key,**simulate(deck,*test))
            cache.write_text(json.dumps(row,allow_nan=False))
        print("done",i,row["after"]["speaker_V"],row["tail"]["speaker_V"],row["samples"],flush=True)
        out.append(row)
    if span:
        return
    result=dict(rows=out,hardware_verified=False,origin_sha=sha256((E/"jack.json").read_bytes()).hexdigest(),
        scope="Same J4 model and loaded source. Compare linear commanded shunt release to held-start and active-start waveforms. Keep the bridge enabled. Measure change relative to 90 us. Timing and sound unverified.")
    (E/"jack-release.json").write_text(json.dumps(result,indent=1,allow_nan=False)+"\n")


if __name__=="__main__":
    run(Path(sys.argv[1]),[int(q) for q in sys.argv[2:]])
