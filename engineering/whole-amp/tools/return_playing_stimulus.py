"""Generate the recorded 20 kHz test level as centered, sample-held BD switching."""
from functools import lru_cache
from hashlib import sha256
from math import ceil, pi, sin
import json
import numpy as np

from check_return_bridge_detector import DELAYS, OVERDRIVE, TRIP_ERROR, corner_matrices, response
from check_return_bridge_pulse import SIM, hammond_bridge, injected_bridge
from check_return_bridge_waveform import change

AUDIO_US = 50.
CARRIER_US = 2.5
CARRIER_EDGE_US = .004
FAULT_EDGE_US = .100
START_CYCLES = 8
FAULT_CARRIER_PHASE = .84375


@lru_cache
def conditions():
    equalizer = json.loads((SIM/"return-fixed-equalizer.json").read_text())
    case, = (r for r in equalizer["rows"] if r["state"]=="active" and r["clean_and_drive_fit"])
    tone, = (r for r in case["tones"] if r["Hz"]==20000)
    evidence = json.loads((SIM/"return-detector-inputs.json").read_text())
    return tone, evidence["timing_by_setting"]["82.5"]


def bridge_legs(stop_us, phase_deg, amplitude=None):
    peak = conditions()[0]["drive_Vpk"] if amplitude is None else amplitude
    legs = [[(0.,0.)],[(0.,0.)]]
    for cycle in range(ceil(stop_us/CARRIER_US)+1):
        mid = CARRIER_US*(cycle+.5)
        envelope = min(1.,mid/(2*AUDIO_US))
        modulation = envelope*peak/15*sin(2*pi*mid/AUDIO_US+phase_deg*pi/180)
        for points, sign in zip(legs,(1,-1),strict=True):
            duration = CARRIER_US*(1+sign*modulation)/2
            lo, hi=mid-duration/2, mid+duration/2
            half=CARRIER_EDGE_US/2
            points.extend(((lo-half,0.),(lo+half,15.),(hi-half,15.),(hi+half,0.)))
    return [np.array(points) for points in legs]


def interp(points,t):
    return np.interp(t,points[:,0],points[:,1])


def introduce_fault(healthy, onset, width, sign):
    waves=[]
    for leg,level in zip(healthy,(7.5*(1+sign),7.5*(1-sign)),strict=True):
        resume=onset+width+FAULT_EDGE_US
        intervention=np.array([(onset,interp(leg,onset)),(onset+FAULT_EDGE_US,level),
                               (onset+width,level),(resume,interp(leg,resume))])
        waves.append(np.vstack((leg[leg[:,0]<onset],intervention,leg[leg[:,0]>resume])))
    return waves


@lru_cache
def matrices(step):
    return corner_matrices(step)


def command_timing(legs, onset, width, sign, step=2):
    # Start five actual switching periods before onset. The passive input has then
    # had over 50 of its differential RC time constants to lose its initial error.
    ns=np.arange(-12500,round(width*1000)+1,step)
    a,b=(interp(leg,onset+ns/1000) for leg in legs)
    if sign < 0:a,b=b,a
    _,late=response(matrices(step),a,b)
    active=ns>=0
    below=ns[active & (late<TRIP_ERROR+OVERDRIVE)]
    crossing=0 if not len(below) else int(below[-1]+step)
    timer=conditions()[1]["latest_timer_ns"]
    high_margin=width*1000-crossing-DELAYS["comparator"]-DELAYS["input_OR"]-timer
    assert high_margin>DELAYS["trip_NOR"]+2
    return dict(overdrive_crossing_ns=crossing, timer_high_margin_ns=high_margin,
                command_us=(crossing+timer+sum(DELAYS.values()))/1000)


def pwl(name,node,points):
    assert np.all(np.diff(points[:,0])>0)
    values=[f"{time:.12f}u {value:.12g}" for time,value in points]
    return f"{name} {node} 0 PWL("+("\n+ ".join(" ".join(values[i:i+6]) for i in range(0,len(values),6)))+")"


def fixture(sic,diode):
    raw=injected_bridge(hammond_bridge(str(sic),str(diode),"active",10e-6,1,.2104))
    prior=json.loads((SIM/"return-bridge-pulse.json").read_text())
    assert sha256(raw.encode()).hexdigest()==prior["healthy_control_deck_sha256"]
    return raw


def playing_deck(base, phase, sign, width, tail_us, control=False, onset_cycles=START_CYCLES, amplitude=None):
    onset=(onset_cycles+phase/360)*AUDIO_US + FAULT_CARRIER_PHASE*CARRIER_US
    stop=onset+tail_us
    healthy=bridge_legs(stop,0,amplitude)
    waves=healthy if control else introduce_fault(healthy,onset,width,sign)
    timing=None
    command=stop+10.
    if not control:
        timing=command_timing(waves,onset,width,sign)
        command=onset+timing["command_us"]
    deck=base
    for leg,good,points in zip(("p","n"),("0.5","-0.5"),waves,strict=True):
        deck=change(deck,f"Vtest{leg} src{leg} 0 DC 0 AC {good}",pwl(f"Vtest{leg}",f"src{leg}",points))
    for suffix in ("","B20"):
        source=f"Vctl13{suffix} cmd13{suffix} island13{suffix}"
        deck=change(deck,source+" -18",source+f" PWL(0 -18 {command:.12f}u -18 {command+.1:.12f}u 0)")
    return deck,onset,stop,timing
