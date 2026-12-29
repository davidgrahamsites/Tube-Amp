"""Combine the two discharge pickup banks and independent return monitor at 4 kS/s.
Pure logic only. No output drivers. This gate precedes the existing reserve and primary checks.
"""
from dataclasses import dataclass
from math import isfinite

COUNT=(6,6,8)
RAIL=1.50
LOW=.90
WARMUP=4
QUIET=200
DISCONNECTED=240


@dataclass(frozen=True)
class Bank:
    identity: str
    serial: int
    samples: tuple
    valid: bool=True
    dc_enabled: bool=True
    power: bool=True
    clock: bool=True
    reference: bool=True
    capture: bool=True
    tap_check: bool=True

    def check(self,idx,quiet=True):
        return (self.identity=='ABW'[idx] and type(self.serial) is int and self.serial>=0 and
                len(self.samples)==COUNT[idx] and all(type(v) in (float,int) and isfinite(v) and
                    abs(v)<=(LOW if idx==2 else RAIL if quiet else 550.) for v in self.samples)
                and all(i is True for i in (self.valid,self.dc_enabled,self.power,self.clock,
                                             self.reference,self.capture,self.tap_check)))


class Gate:
    def __init__(self):
        self.last=None
        self.numbers=None
        self.clean=0
        self.quiet=None
        self.open=None
        self.ready=False
        self.vals_ok=False
        self.integrity_ok=False

    def check(self,tick,banks,mirrors,no_ac):
        n=tuple(b.serial for b in banks)
        fresh=(type(tick) is int and tick>=0 and len(n)==3 and
               all(type(z) is int and z>=0 for z in n) and (self.last is None or
               (tick==self.last+1 and len(self.numbers)==3 and
                all(type(b) is int and a==b+1 for a,b in zip(n,self.numbers)))))
        self.last=tick if type(tick) is int else None
        self.numbers=n
        self.integrity_ok=fresh and all(b.check(i,quiet=False) for i,b in enumerate(banks))
        valid=self.integrity_ok and all(b.check(i) for i,b in enumerate(banks))
        self.clean=min(self.clean+1,WARMUP+1) if valid else 0
        self.vals_ok=self.clean>WARMUP
        if not self.vals_ok:
            self.quiet=None
        elif self.quiet is None:
            self.quiet=tick
        if not (fresh and len(mirrors)==2 and all(q is True for q in mirrors) and no_ac is True):
            self.open=None
        elif self.open is None:
            self.open=tick
        self.ready=(self.quiet is not None and self.open is not None and
                    tick-self.quiet>=QUIET and tick-self.open>=DISCONNECTED)
        return self.ready


class LastCheck:
    """Latch any pre-closure veto across the slower command checks. Never self-reset."""
    def __init__(self):
        self.failed=False
        self.seen_ac=False

    def sample(self,phase,signals_ok,main,integrity):
        if self.failed:return False
        if integrity is not True or phase not in ('ready','test_k2','release_k2','pick_k1','pick_pair','run'):
            self.failed=True
        elif self.seen_ac:
            if main is not True:
                self.failed=True
        elif main is True and phase=='pick_pair':
            # After primary contact, a rail increase is expected. This no longer proves a quiet output.
            self.seen_ac=True
        elif main is not False or not signals_ok or phase=='run':
            self.failed=True
        return not self.failed
