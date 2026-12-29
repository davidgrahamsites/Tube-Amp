"""Tie T1 permission to the current analog test and the two new conversions."""
from dataclasses import dataclass
from ledger_trial import Status,Reading
from proof_bounds import scores,current,TIMES_MS

SEQUENCES=((0,12,24,12,0),(0,24,12,24,0))
MAX_CYCLE=(1<<64)-1

@dataclass(frozen=True)
class Capture:
    # The channel hardware supplies these flags before the software buffer.
    cleared:bool
    low_seen:bool
    rises:int
    conversion:tuple
    start_us:int
    end_us:int
    overrun:bool
    fresh:Reading

@dataclass(frozen=True)
class Live:
    # Separate direct window comparators. The ADC buffer cannot set these flags.
    level:int
    observed:bool
    voltage:tuple
    milliamps:tuple

def valid_span(v):
    return isinstance(v,tuple) and len(v)==2 and all(type(a)in(int,float)for a in v) and -1000<=v[0]<=v[1]<=1000

def in_band(volts,amps,level):
    return (valid_span(volts) and valid_span(amps) and
            scores(volts,level,1.,.12,28.31)['margin']>0 and current(amps,level)['margin']>0)

def accepts(capture,live,channel,cycle,index,level):
    end=int(round(TIMES_MS[index]*1000))
    if not isinstance(capture,Capture)or not isinstance(live,Live):
        return False
    f=capture.fresh
    return (capture.cleared is True and capture.low_seen is True and
            capture.rises==1 and capture.overrun is False and
            capture.conversion==(cycle,index) and capture.start_us==end-200 and capture.end_us==end
            and isinstance(f,Reading) and f.source==channel and f.alive is True
            and f.epoch==cycle and f.index==index and f.end_ms==TIMES_MS[index]
            and live.level==level and live.observed is True
            and in_band(live.voltage,live.milliamps,level)
            and in_band(f.voltage,f.milliamps,level))

class Gate:
    """Use a retained counter. Fail on missing history, duplicate data or a timeout."""
    def __init__(self,retained):
        self.retained=retained
        self.levels=None
        self.index=0

    def start(self,stored,ready):
        if (self.levels is not None or type(self.retained)!=int or
            not 0<=self.retained<MAX_CYCLE or type(stored)!=int or
            stored!=self.retained+1 or not ready.valid(stored)):
            self.levels=None
            return False
        self.retained=stored
        self.levels=SEQUENCES[(stored-1)%2]
        self.index=0
        return True

    def observe(self,status,channels):
        i=self.index
        if (self.levels is None or not status.valid(self.retained) or i>=5 or not isinstance(channels,tuple) or
            len(channels)!=2 or not all(isinstance(item,tuple) and len(item)==2 for item in channels) or
            not all(accepts(a,b,k,self.retained,i,self.levels[i])
                    for (a,b),k in zip(channels,'AB'))):
            self.levels=None
            return False
        self.index+=1
        return True

    def finish(self,status,open_a,open_b,off,now_us):
        valid=(self.levels is not None and self.index==5 and status.valid(self.retained)
               and open_a is True and open_b is True and off is True and 11000<=now_us<=12000)
        self.levels=None
        return valid
