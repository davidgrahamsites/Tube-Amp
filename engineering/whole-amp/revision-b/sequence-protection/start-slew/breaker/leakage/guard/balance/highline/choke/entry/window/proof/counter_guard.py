"""Check two independent request counters before running the current test."""
from live_cycle import Request,Status,LAST

def legal(source):
    return type(source)is int and 0<=source<=LAST

class Retention:
    """Use separate retained lanes. Never repair an unknown counter from a guessed value."""
    def __init__(self,a,b):
        self.previous=(a,b)
        self.authority=None
        self.tripped=False

    def reserve(self,report_a,report_b,status):
        a,b=self.previous
        if (self.tripped or self.authority is not None or not legal(a) or not legal(b) or
            a!=b or a>=LAST or not legal(report_a) or not legal(report_b) or
            report_a!=a+1 or report_b!=b+1):
            self.tripped=True
            self.authority=None
            return False
        # Consume both durable records before starting the source. If there
        # is a reset, a new read starts at the higher stored number.
        self.previous=(report_a,report_b)
        self.authority=Request(a)
        if not self.authority.begin(report_a,status):
            self.authority=None
            return False
        return True

    def tick(self,readback,status,pair):
        if not self._agree(readback) or not self.authority.clock(status,pair):
            self.authority=None
            return False
        return True

    def _agree(self,readback):
        if not self.authority or self.tripped:
            return False
        if readback!=self.previous or readback!=(self.authority.epoch,)*2 or not all(map(legal,readback)):
            self.tripped=True
            return False
        return True

    def take(self,readback,status,open_a,open_b,off,microseconds):
        ok=self._agree(readback) and self.authority.transfer(status,open_a,open_b,off,microseconds)
        self.authority=None
        return ok
