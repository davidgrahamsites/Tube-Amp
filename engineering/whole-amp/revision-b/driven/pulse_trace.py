"""Run a continuous T05 switching trace from time zero. Keep diagnostics on truncation."""
from pathlib import Path
from unittest.mock import patch
import numpy as np
import sys,time,resource,json
import held_pwm as hold
from held_pwm import h,fit,read,sha,HZ

CODE={**hold.CODE,Path(__file__).name:sha(Path(__file__)),Path(h.SP.__file__).name:sha(Path(h.SP.__file__))}
STEPS=2400
COUNT=720
K=1.e-9


class Log(list):
    marker=0.
    def append(self,line):
        super().append(line)
        if "Reference value" in line and ":" in line:
            try:now=float(line.split(":")[-1].strip())
            except ValueError:return
            if now>=self.marker:
                print("pulse_trace.py time",now,"s",round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1048576),"MiB",flush=True)
                self.marker=now+.0005
        if line.startswith("stderr") and "Warning: singular matrix" not in line:print(line.rstrip()[:250],flush=True)


def prepare(work,ix,khz,ns):
    assert (ix,khz) in ((1,376),(2,424),(1,424),(2,376),(1,400),(2,400)) and ns in (5,8,9,10)
    key=fit.NAMES[ix]
    meta,d,_,_=fit.load(fit.address(work,key))
    doc,ta,ys=hold.read_source(work,key,STEPS,COUNT)
    assert doc["raw"]==meta["trace"] and doc["initial_abs_V"]<.0005
    deck,mid,cmd,area=hold.deck_for(d,ta,ys,khz,COUNT)
    tag=f"continuous-{key}-{khz}-{ns}"
    job=dict(tag=tag,code=CODE,fixture=h.rm.fixture_hash(deck),analog=doc,carrier=khz,ns=ns,steps=STEPS,cycles=COUNT,
         pulses=len(mid),area_error_V=area,hardware_verified=False,operation_authorized=False,release=False)
    return job,deck,(meta,d,mid,cmd)


def rec(work,job):
    return (work/"fitted-drive"/job["tag"]).with_suffix(".json")


def simulate(deck,job,out,pilot=False):
    sp=h.SP
    stop=10.e-6 if pilot else COUNT/HZ
    limit=job["ns"]*K
    log=Log()
    started=time.monotonic()
    with patch.object(sp,"logs",log):
        sp.load(deck)
        try:
            sp.cmd("option itl4=600 method=gear")
            sp.cmd("save time "+" ".join(f"v({k})"for k in h.NODES)+" i(veqsense)")
            print("pulse_trace.py start",job["tag"],stop,limit,flush=True)
            sp.cmd(f"tran {limit:.11g} {stop:.11g} 0 {limit:.11g}")
            trace=sp.vector("time")
            elapsed=time.monotonic()-started
            print("pulse_trace.py returned",len(trace),trace[-1:] or "empty",round(elapsed,2),"seconds",flush=True)
            if not trace or trace[0]!=0. or abs(trace[-1]-stop)>1.e-11:
                print("pulse_trace.py run incomplete",log[-20:],flush=True)
                raise ArithmeticError("No valid end window")
            t=np.asarray(trace)
            del trace
            dt=np.diff(t)
            assert np.min(dt)>0 and np.max(dt)<=limit*1.0001 and np.isfinite(t).all()
            if pilot:return
            # Keep startup, all cycle end times and the final 11 complete cycles.
            # Integrate current only within the two stored continuous windows.
            bins={"start":slice(0,int(np.searchsorted(t,18/HZ))+1),
                  "end":slice(int(np.searchsorted(t,(COUNT-11)/HZ))-1,None)}
            indices=np.searchsorted(t,np.arange(1,COUNT+1)/HZ).clip(max=len(t)-1)
            assert len(indices)==COUNT and np.max(abs(t[indices]-np.arange(1,COUNT+1)/HZ))<=limit*1.0001
            data={key+"_t":t[s]for key,s in bins.items()}
            data["cycle_end_s"]=t[indices]
            names={k:"v("+k+")"for k in h.NODES}
            names["filter_draw"]="veqsense#branch"
            for k,name in names.items():
                v=np.array(sp.vector(name))
                assert v.shape==t.shape and np.isfinite(v).all()
                if k=="filter_draw":v=-v
                if k in ("srcp","srcn"):assert v.min()>=-1.e-7 and v.max()<=15.000001
                for key,s in bins.items():data[key+"_"+k]=v[s].copy()
                del v
            sample=out.with_suffix(".npz")
            np.savez_compressed(sample,**data)
            report=dict(job=job,samples=len(t),duration_s=float(t[-1]),largest_s=float(dt.max()),smallest_s=float(dt.min()),
                trace=sha(sample),elapsed_s=elapsed,final_message=log[-1].strip())
            out.write_text(json.dumps(report,indent=1,allow_nan=False)+"\n")
        finally:
            sp.cmd("destroy all")
            sp.cmd("remcirc")


def verify(path,job):
    x=read(path)
    assert x["job"]==job and x["trace"]==sha(path.with_suffix(".npz"))
    assert x["largest_s"]<=job["ns"]*K*1.0001 and x["smallest_s"]>0
    assert abs(x["duration_s"]-COUNT/HZ)<1.e-11 and x["samples"]*x["largest_s"]>=COUNT/HZ
    with np.load(path.with_suffix(".npz"),allow_pickle=False)as z:
        assert z["start_t"][0]==0. and z["end_t"][0]<(COUNT-11)/HZ
        assert z["start_t"][-1]>=18/HZ and z["end_t"][-1]==x["duration_s"]
        assert len(z["cycle_end_s"])==COUNT
        for tag in ("start","end"):
            t=z[tag+"_t"]
            assert np.diff(t).min()>0 and np.diff(t).max()<=job["ns"]*K*1.0001
            assert all(z[tag+"_"+k].shape==t.shape and np.isfinite(z[tag+"_"+k]).all()for k in (*h.NODES,"filter_draw"))
    print("pulse_trace.py verified",job["tag"],x["samples"],x["duration_s"],flush=True)


if __name__=="__main__":
    assert __debug__
    root=Path(sys.argv[1])
    job,d,_=prepare(root,*map(int,sys.argv[2].split(":")))
    dest=rec(root,job)
    if "--pilot" in sys.argv:simulate(d,job,dest,True)
    else:
        if "--check" not in sys.argv and not dest.exists():simulate(d,job,dest)
        verify(dest,job)
