"""Evaluate the loaded receiver from the start of the shunt command plus 100 ns."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

from check_return_bridge_waveform import sp
from return_playing_stimulus import AUDIO_US, conditions, fixture, playing_deck

def window(t,x,lo,hi):
    keep=(t>lo)&(t<hi)
    return np.r_[lo,t[keep],hi],np.r_[np.interp(lo,t,x),x[keep],np.interp(hi,t,x)]


def evaluate(base,phase,sign,width,step,tail=55.,control=False,onset_cycles=8,method="trap",amplitude=None):
    deck,onset,stop,timing=playing_deck(base,phase,sign,width,tail,control=control,onset_cycles=onset_cycles,amplitude=amplitude)
    sp.load(deck)
    try:
        sp.cmd(f"option itl4=300 method={method}")
        nodes=("v(fx_return)","v(srcp)","v(srcn)","v(cmd13)","v(island13)","v(cmd13b20)","v(island13b20)","i(lfilterp)","i(lfiltern)")
        sp.cmd("save "+" ".join(nodes))
        sp.cmd(f"tran {step}n {stop:.12f}u 0 {step}n")
        t=1e6*np.array(sp.vector("time"))
        if t[-1]<stop-1e-6:
            raise RuntimeError((phase,sign,width,step,float(t[-1]),sp.logs[-5:]))
        v={n:np.asarray(sp.vector(n)) for n in nodes}
        assert all(np.isfinite(x).all() for x in v.values())
    finally:
        sp.cmd("destroy all");sp.cmd("remcirc")
    rx=v["v(fx_return)"]
    samples=np.arange(1024)*AUDIO_US/1024
    recent=np.interp(onset-AUDIO_US+samples,t,rx)
    previous=np.interp(onset-2*AUDIO_US+samples,t,rx)
    phasor=2*np.fft.rfft(recent)/len(recent)
    row=dict(phase_deg=phase,polarity=sign,width_us=width,requested_step_ns=step,integration=method,
             completed_us=float(t[-1]),onset_us=onset,deck_sha256=sha256(deck.encode()).hexdigest(),
             prefault_fundamental_Vpk=abs(phasor[1]),prefault_peak_V=float(max(abs(recent))),
             prefault_at_onset_V=float(np.interp(onset,t,rx)),prefault_cycle_delta_V=float(max(abs(recent-previous))),
             current_peak_A=float(max(np.max(abs(v[n])) for n in ("i(lfilterp)","i(lfiltern)"))))
    if control:return row
    command=onset+timing["command_us"]
    for suffix in ("","b20"):
        gate=v[f"v(cmd13{suffix})"]-v[f"v(island13{suffix})"]
        assert abs(np.interp(command,t,gate)+18)<.005 and abs(np.interp(command+.1,t,gate))<.005
    tv,x=window(t,rx,command+.100,stop)
    i=np.argmax(abs(x))
    row.update(timing=timing,criterion_start_us=command+.100,JR1_at_100ns_V=float(x[0]),
               max_absolute_residual_V=float(abs(x[i])),residual_peak_after_command_ns=float((tv[i]-command)*1000),
               PASS_residual=bool(np.max(abs(x))<=1.),end_JR1_V=float(rx[-1]))
    return row


if __name__=="__main__":
    sic,diode,phase,sign,width,step,tail,control,out=sys.argv[1:]
    row=evaluate(fixture(sic,diode),int(phase),int(sign),float(width),float(step),float(tail),control=="control")
    Path(out).write_text(json.dumps(row,indent=2,allow_nan=False)+"\n")
    print(json.dumps(row))
