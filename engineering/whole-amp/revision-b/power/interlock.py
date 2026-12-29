"""Restart permissive model only. No connection to any instrument or actuator."""
from dataclasses import dataclass
from math import isfinite


PORTS = ('C29_C30', 'C26', 'SCREEN_LIMITED', 'SCREEN_MON', 'C13_C25', 'C12')
LIMIT = 4.0
RATE = 4000
LOW_DWELL = 200
OPEN_DWELL = 240


@dataclass(frozen=True)
class Frame:
    serial: int
    volts: tuple
    crc: bool = True
    power: bool = True
    reference: bool = True
    return_path: bool = True
    capture_clear: bool = True

    def low(self):
        present = self.crc and self.power and self.reference and self.return_path and self.capture_clear
        return present and len(self.volts)==len(PORTS) and all(
            isfinite(v) and abs(v)<=LIMIT for v in self.volts)


class Isolation:
    """Evaluate two complete, separately wired banks on an independent 4 kHz clock."""
    def __init__(self):
        self.previous_tick = None
        self.previous_serials = None
        self.quiet_since = None
        self.isolated_since = None
        self.valid_low_now = False

    def sample(self,tick,a,b,mirrors,ac_absent):
        seq = (a.serial,b.serial)
        valid = self.previous_tick is None or (
            tick == self.previous_tick+1 and
            all(n == p+1 for n,p in zip(seq,self.previous_serials)))
        self.previous_tick=tick
        self.previous_serials=seq
        self.valid_low_now = valid and a.low() and b.low()
        if not self.valid_low_now:
            self.quiet_since=None
        elif self.quiet_since is None:
            self.quiet_since=tick
        if not (valid and tuple(mirrors)==(True,True) and ac_absent):
            self.isolated_since=None
        elif self.isolated_since is None:
            self.isolated_since=tick
        return (self.quiet_since is not None and tick-self.quiet_since>=LOW_DWELL and
                self.isolated_since is not None and tick-self.isolated_since>=OPEN_DWELL)
