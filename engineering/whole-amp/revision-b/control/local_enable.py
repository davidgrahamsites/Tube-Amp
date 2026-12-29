"""Separate a one-time 12 V enable request from later permission to close the primary contacts."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Observation:
    tick: int
    request: bool
    q: bool
    raw_ok: bool=True
    rail_ok: bool=True
    pilot_ok: bool=True
    watchdog: bool=True
    feedback_valid: bool=True
    reset_released: bool=True
    contacts_open: bool=True
    primary_inhibited: bool=True
    running: bool=False


@dataclass(frozen=True)
class Decision:
    clear: bool
    clock: bool
    active: bool
    reason: str


class LocalEnable:
    """Emit one edge after a new low-to-high operator request. An edge never grants primary power."""
    RELEASE_TICKS=4

    def __init__(self):
        self.last=None
        self.low_since=None
        self.state='idle'
        self.loss_seen=False
        self.recent_request=False
        self.edge_used=False

    def lost(self):
        # Hardware must hold this event and clear Q without waiting for the next 250 us tick.
        self.loss_seen=True
        return self.stop('external loss')

    def stop(self,why):
        self.low_since=None
        self.state='blocked'
        return Decision(True,False,False,why)

    def sample(self,o):
        if self.state=='blocked' or self.loss_seen:return self.stop('retained inhibit')
        if type(o) is not Observation or type(o.tick) is not int or o.tick<0:return self.stop('frame')
        if self.last is not None and o.tick!=self.last+1:return self.stop('tick')
        self.last=o.tick
        if not all(type(x) is bool for k,x in vars(o).items() if k!='tick'):return self.stop('unknown')
        if not all((o.raw_ok,o.rail_ok,o.pilot_ok,o.watchdog,o.feedback_valid,o.reset_released)):
            return self.stop('supply or detector')
        if self.state!='active' and (not o.contacts_open or not o.primary_inhibited or o.running):
            return self.stop('primary not isolated')
        if self.state=='active':
            if not o.q:return self.stop('lost feedback')
            if not o.running and (not o.contacts_open or not o.primary_inhibited):
                return self.stop('uncommanded closure')
            return Decision(False,False,True,'12 V only')
        if self.state=='confirm':
            if not o.q:return self.stop('no response')
            self.state='active'
            return Decision(False,False,True,'12 V only')
        if o.q:return self.stop('Q already high')
        if not o.request:
            if self.low_since is None:self.low_since=o.tick
            self.recent_request=False
            return Decision(False,False,False,'released')
        ready=(self.low_since is not None and o.tick-self.low_since>self.RELEASE_TICKS
               and not self.recent_request and not self.edge_used)
        self.recent_request=True
        self.low_since=None
        if not ready:return Decision(False,False,False,'wait for release')
        self.state='confirm'
        self.edge_used=True
        return Decision(False,True,False,'one qualified edge')
