"""Use terminal current and voltage to identify the start request before allowing T1."""
from dataclasses import dataclass
from request_code import LAST,START_US,SLOT_US,levels
from fresh import in_band,SEQUENCES,TIMES_MS,Status

@dataclass(frozen=True)
class Sample:
    counter:int
    index:int
    end_us:int
    voltage:tuple
    current:tuple
    lane:str
    source:str
    start_us:int
    cleared:bool=True
    low_ready:bool=True
    count:int=1
    overrun:bool=False

    def valid(self,cycle,index,end_us,level):
        width=100 if 5<=index<69 else 200
        return (all(type(v) is int for v in
                    (self.counter,self.index,self.start_us,self.end_us,self.count)) and
                self.start_us==end_us-width and self.counter==cycle and self.index==index and self.end_us==end_us and
                self.cleared is True and self.low_ready is True and self.count==1 and
                self.overrun is False and in_band(self.voltage,self.current,level))

def valid_state(status,cycle):
    return type(status) is Status and type(status.epoch)is int and status.valid(cycle)

def expected(cycle):
    initial=SEQUENCES[(cycle-1)%2]
    for t,level in zip(TIMES_MS,initial):
        yield round(t*1000),level
    for j,level in enumerate(levels(cycle)):
        yield START_US+j*SLOT_US+230,level
    yield 32850,0

@dataclass(frozen=True)
class Channel:
    name:str
    buffer:Sample
    direct:Sample

class Request:
    """Clear on an invalid transition. Consume the number even after a failed attempt."""
    def __init__(self,retained):
        self.epoch=retained
        self.open=False

    def begin(self,readback,status):
        if (self.open or type(self.epoch)!=int or not 0<=self.epoch<LAST or
            type(readback)!=int or readback!=self.epoch+1 or not valid_state(status,readback)):
            self.open=False
            return False
        self.epoch=readback
        self.sequence=tuple(expected(readback))
        self.index=0
        self.open=True
        return True

    def clock(self,status,pair):
        i=getattr(self,'index',0)
        if (not self.open or not valid_state(status,self.epoch) or i>=len(self.sequence)
            or not isinstance(pair,tuple) or len(pair)!=2):
            self.open=False
            return False
        end,level=self.sequence[i]
        for key,item in zip('AB',pair):
            if (not isinstance(item,Channel) or item.name!=key or
                any(type(s) is not Sample or s.lane!=key or s.source!=port or
                    not s.valid(self.epoch,i,end,level)
                    for port,s in [('buffer',item.buffer),('direct',item.direct)])):
                self.open=False
                return False
        self.index+=1
        return True

    def transfer(self,status,open_a,open_b,source_off,now_us):
        ok=(self.open and valid_state(status,self.epoch) and self.index==len(self.sequence)
            and open_a is True and open_b is True and source_off is True
            and type(now_us) is int and 33000<=now_us<=34000)
        self.open=False
        return ok
