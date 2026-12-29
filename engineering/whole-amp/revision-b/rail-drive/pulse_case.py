"""Standalone T05-B rail cases. Read the fitted command model. Never edit a cached deck."""
from pathlib import Path
from unittest.mock import patch
import sys
import hashlib
import numpy as np

HERE=Path(__file__).resolve().parent
R=HERE.parent
sys.path.insert(0,str(R/"driven"))
import fitted as lib
from fitted import h, currents as meter, read, sha

RAIL=15.75
PEAK={"fixed":1.35,"increased":1.4175}
CODES=("bound-low","bound-high")
FREQ=(376,400,424)
PERIOD=1/20000
CYCLES=18


def deck_for(work,key,drive):
    assert key in CODES and drive in PEAK
    meta,source,_,_=lib.load(lib.address(work,key))
    assert "VLV pos15 0 15" in source and "VNEG neg15 0 -15" in source
    assert source.count("Veqsense eqv pos15 0")==source.count("Bpedal pedal 0 V=1.35*")==1
    deck=source.replace("Veqsense eqv pos15 0","Veqsense eqv 0 15.75")
    deck=deck.replace("Bpedal pedal 0 V=1.35*",f"Bpedal pedal 0 V={PEAK[drive]}*")
    hint,=[s for s in deck.splitlines() if s.startswith(".nodeset v(eqref)")]
    deck=deck.replace(hint,hint.replace("=7.5","=7.875"))
    assert deck.count("7.875")==7 and meta["request"]["hz"]==20000
    return meta,deck


def pulses(deck,source,khz,rail=RAIL):
    assert khz in FREQ and rail in (15.,RAIL)
    per=1000./khz
    n=int(np.ceil(900/per-1.e-10))
    centers=per*(np.arange(n)+.5)
    samples=(centers-(centers>900)*50)*1.e-6
    lines=[next(s for s in deck.splitlines() if s.startswith("Bsrc"+suffix+" ")) for suffix in "pn"]
    k=[float(s.split("7.5+(")[1].split(")*v(signal)")[0]) for s in lines]
    assert k[0]==-k[1]
    gain=k[0]*2
    cmd=source.copy()
    assert cmd[0]==0 and len(cmd)==len(samples)
    assert np.max(abs(cmd))<rail
    pwm=lib.full.pwm
    area=[]
    with patch.object(pwm,"CARRIER_US",per),patch.object(pwm,"SUPPLY",rail):
        for name,old,sign in zip(("srcp","srcn"),lines,(1,-1)):
            points=pwm.switching_leg(cmd,sign)
            q=points[1:].reshape(-1,4,2)
            area.append((np.diff(q[:,:,0],axis=1)*(q[:,1:,1]+q[:,:-1,1])*.5).sum(axis=1)/per)
            deck=deck.replace(old,pwm.pwl("V"+name,name,points))
    delta=float(max(abs(area[0]-area[1]-cmd)))
    assert delta<1.e-8 and "Bsrcp " not in deck and "Bsrcn " not in deck
    return deck,samples,gain,cmd,delta


def stamp():
    paths=(__file__,meter.__file__,h.__file__,lib.full.pwm.__file__,h.v.j.cm.__file__,h.SP.__file__)
    return {Path(q).name:sha(Path(q)) for q in paths}


def extract(meta,deck,drive):
    avg=deck.replace(" 0 V=7.5+("," 0 V=7.875+(")
    assert avg.count(" 0 V=7.875+(")==2
    print("pulse_case.py analog",meta["key"],drive,h.rm.fixture_hash(avg)[:15],flush=True)
    t,w=h.capture(avg,2400,18)
    cmd=w["srcp"]-w["srcn"]
    assert abs(cmd).max()<RAIL and abs(w["pedal"]).max()<=PEAK[drive]+1e-10
    direct={}
    for khz in FREQ:
        per=1000./khz
        n=int(np.ceil(900/per-1.e-10))
        a=per*(np.arange(n)+.5)
        sample=(a-(a>900)*50)*1e-6
        u=np.interp(sample,t,cmd)
        first=float(u[0])
        assert abs(first)<.001,first
        u[0]=0
        d,s,g,_,err=pulses(deck,u,khz)
        assert np.array_equal(sample,s) and np.max(abs(g*w["signal"]-cmd))<1.e-7
        direct[str(khz)]=dict(samples_V=u.tolist(),original_first_V=first,area_error_V=err,
                              deck=h.rm.fixture_hash(d))
    return dict(drive=drive,pedal_peak_V=PEAK[drive],case=meta["key"],rail_V=RAIL,stamp=stamp(),
                source=meta["fixture"],deck=h.rm.fixture_hash(avg),samples=len(t),
                trace=hashlib.sha256(t.tobytes()+cmd.tobytes()).hexdigest(),
                command=direct,release=False,hardware_verified=False)


def target(key,drive):
    assert key in CODES and drive in PEAK
    return HERE/f"command-{key}-{drive}.json"


if __name__=="__main__":
    import json, resource
    assert __debug__
    root,key,drive=sys.argv[1:]
    path=target(key,drive)
    if path.exists():raise SystemExit("Examine existing record first.")
    info,d=deck_for(Path(root),key,drive)
    out=extract(info,d,drive)
    print("pulse_case.py verified",out["samples"],resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1024**2,"MiB")
    path.write_text(json.dumps(out,allow_nan=False,separators=(",",":"))+"\n")
