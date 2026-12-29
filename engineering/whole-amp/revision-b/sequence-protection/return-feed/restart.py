"""Reference state logic only. Isolate all contacts on a bad reading or a lost rail."""
from dataclasses import dataclass
from math import isfinite
from charge import WAIT

@dataclass(frozen=True)
class Frame:
    us:int
    sequence:int
    raw:float=0.
    va:float=0.
    vp:float=0.
    v3:float=0.
    signal:float=0.
    ramp:float=0.
    boot:int=None
    settled:bool=False
    reset:bool=False
    arm:bool=False
    power_ok:bool=False
    detector_ok:bool=False
    request_ok:bool=False
    permit_b:bool=False
    blocked:bool=False
    returned:bool=False
    stopped:bool=True

    def valid(self):
        return (all(type(q) is bool for q in (self.settled,self.reset,self.arm,self.power_ok,
                self.detector_ok,self.request_ok,self.permit_b,self.blocked,self.returned,self.stopped))
                and type(self.boot)is int and 1<=self.boot<=4294967295
                and type(self.us)is int and type(self.sequence)is int
                and 0<=self.us<2**63 and 1<=self.sequence<2**63
                and all(type(q) in (int,float) and -.005<=q<=15.75 and isfinite(q)
                    for q in (self.raw,self.va,self.vp,self.v3,self.signal,self.ramp))
                and self.v3<=3.4 and self.signal<=8.1)
    def cold(self):
        # Conservative trial. Require closed sensors, not elapsed time.
        return max(self.raw,self.va,self.vp,self.v3,self.signal,self.ramp)<=.05 and self.stopped
    def ready(self):
        return 14.5<=self.raw<=15.75 and self.va>=10.71 and self.vp>=14.25 and self.v3>=3.12


@dataclass(frozen=True)
class Outputs:
    step:str='locked'
    raw:bool=False
    en5:bool=False
    enable:bool=False


class Switch:
    """A separate set-dominant hardware inhibit must interrupt between observations."""
    def __init__(self,token_a,token_b):
        # These are independent readbacks of the newly consumed start number.
        # A common rollback remains outside this software comparison.
        good=type(token_a)is int and type(token_b)is int and token_a==token_b and 1<=token_a<2**32
        self.boot=token_a if good else None
        self.seen=(0,-1)
        self.step='locked'
        self.last=None
        self.gate=None

    def stop(self):
        self.last=self.gate=None
        self.step='locked'
        return Outputs()

    def read(self,m):
        old=self.last
        if not isinstance(m,Frame) or not m.valid():return self.stop()
        if m.boot!=self.boot or m.sequence<=self.seen[0] or m.us<=self.seen[1]:
            return self.stop()
        if old and (not 0<m.us-old.us<=1000 or m.sequence!=old.sequence+1):
            return self.stop()
        self.seen=(m.sequence,m.us)
        if self.step in ('locked','off','reset','armed') and m.settled:return self.stop()
        if (m.blocked or m.returned or not all((m.power_ok,m.detector_ok,
                      m.request_ok,m.permit_b))):return self.stop()
        self.last=m
        if self.step=='locked':
            if m.cold() and not m.arm and not m.reset:
                self.step='off'
            return Outputs(self.step)
        if self.step=='off':
            if m.arm or not m.cold():return self.stop()
            if m.reset:self.step='reset'
            return Outputs(self.step)
        if self.step=='reset':
            if m.arm or not m.cold():return self.stop()
            if not m.reset:self.step='armed'
            return Outputs(self.step)
        if m.reset:return self.stop()
        if self.step=='armed':
            if not m.cold():return self.stop()
            if m.arm:
                self.step='input'
                self.gate=m.us
            return Outputs(self.step,m.arm)
        if not m.arm:return self.stop()
        if self.step=='input':
            if not m.stopped or max(m.vp,m.ramp,m.signal,m.v3)>.05 or m.us-self.gate>100000:
                return self.stop()
            if m.settled:
                if m.raw<14.5:return self.stop()
                self.gate=m.us
                self.step='settle'
            return Outputs(self.step,True)
        if m.raw<14.5 or not m.settled:return self.stop()
        if self.step=='settle':
            if not m.stopped or max(m.vp,m.ramp,m.v3,m.signal)>.05:return self.stop()
            if m.us-self.gate>=round(WAIT*1e6) and m.va>=10.71:
                self.gate=m.us
                self.step='ramp'
            elif m.us-self.gate>1000000:return self.stop()
        elif self.step=='ramp':
            if m.va<10.71 or not m.stopped or m.us-self.gate>8000000:return self.stop()
            if m.ready():
                self.gate=m.us
                self.step='confirm'
        elif self.step=='confirm':
            if not m.ready() or not m.stopped:return self.stop()
            if m.us-self.gate>=20000:self.step='enabled'
        elif self.step=='enabled':
            if not m.ready():return self.stop()
        else:return self.stop()
        return Outputs(self.step,True,self.step in ('ramp','confirm','enabled'),self.step=='enabled')
