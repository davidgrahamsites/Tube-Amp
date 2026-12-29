"""Replay command geometry and check the moment calculation against the archived 15 V pulses."""
from pathlib import Path
import sys
import numpy as np
from switched import HERE,prep,stamp,cmd,h,read,meter
from integrate import integrate

REFERENCE=HERE.parent/"evidence/fitted-switching.json"


def verify(work):
    direct=list(HERE.glob("pulse-bound-*.json"))
    assert direct
    worst=0.
    for case in read(REFERENCE)["cases"]:
        endpoint=case["key"]
        k=case["khz"]
        path=cmd.lib.base(work,endpoint,k,10).with_suffix(".npz")
        source=case["pulse"]
        assert cmd.sha(path)==source["meta"]["sha"]
        deck=cmd.lib.address(work,endpoint).with_suffix(".cir").read_text()
        assert h.rm.fixture_hash(deck)==case["calibration"]["transient"]
        with np.load(path,allow_pickle=False) as x:
            w={s:x[s] for s in ("srcp","srcn","legp","legn","fp","aftercu","winding","port")}
            z=integrate(meter,deck,x["t"],w,15.)
        for idx,label in enumerate(("L1","L2","low","C17","C18")):
            diff=abs(np.sqrt(z[idx,idx])-source["reading"]["channels"][label]["rms_A"])
            worst=max(worst,diff)
        assert abs(z[5,6]*15-source["reading"]["watts"]["output_W"])<1.e-8
    assert worst<1.e-9
    for path in direct:
        doc=read(path)
        key,drive,k=doc["case"],doc["drive"],doc["carrier_kHz"]
        m,d,samples,gain,v=prep(work,key,drive,k)
        error_source=doc["sample_error_V"]
        assert doc["stamp"]==stamp(key,drive)
        assert h.rm.fixture_hash(d)==doc["fixture"] and m["fixture"]==doc["source"]
        assert v[0]==0 and min(samples)>=0 and max(samples)<.0009
        assert 9<gain<11 and max(abs(v))<15.75 and error_source<.001
        assert "Veqsense eqv 0 15.75" in d and "VLV pos15 0 15" in d and "VNEG neg15 0 -15" in d
        assert f"Bpedal pedal 0 V={cmd.PEAK[drive]}*" in d and abs(doc["reading"]["watts"]["error_W"])<.001
    a,b=(read(cmd.target("bound-low",drive))["command"] for drive in ("fixed","increased"))
    errors=[]
    for k in (376,400,424):
        x,y=(np.asarray(s[str(k)]["samples_V"]) for s in (a,b))
        assert x.shape==y.shape and x[0]==y[0]==0 and min(y)>-4.3 and max(y)<4.3
        errors.append(float(max(abs(1.05*x-y))))
    assert max(errors)<4.e-6
    print("verify_inputs.py command deviation V",max(errors))
    print("verify_inputs.py",len(direct),"source decks and 6 archived direct moments. Max RMS change",worst,"A")


if __name__=="__main__":
    assert __debug__
    verify(Path(sys.argv[1]))
