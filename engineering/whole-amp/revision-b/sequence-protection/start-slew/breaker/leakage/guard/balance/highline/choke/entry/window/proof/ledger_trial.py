"""Model the one-use precondition for a cold start. No hardware driver or I/O."""
from dataclasses import dataclass,replace
from proof_bounds import scores,current,LEVELS,TIMES_MS

@dataclass(frozen=True)
class Status:
    epoch:int
    isolated:bool=True
    pilot_ok:bool=True
    ac_open:bool=True
    coils_off:bool=True
    fresh_reset:bool=True
    capacitors_low:bool=True
    muted:bool=True
    current_limit_ok:bool=True
    no_trip:bool=True

    def valid(self,epoch):
        return self.epoch==epoch and all(value is True for k,value in vars(self).items() if k!='epoch')

@dataclass(frozen=True)
class Reading:
    source:str
    epoch:int
    index:int
    end_ms:float
    voltage:tuple
    milliamps:tuple
    alive:bool=True

    def checked(self,source,epoch,i):
        if (self.source,self.epoch,self.index,self.end_ms,self.alive)!=(source,epoch,i,TIMES_MS[i],True):
            return False
        if any(len(s)!=2 or not -1000<=s[0]<=s[1]<=1000 for s in (self.voltage,self.milliamps)):
            return False
        level=LEVELS[i]
        return scores(self.voltage,level,1.,.12,28.31)['margin']>0 and current(self.milliamps,level)['margin']>0

@dataclass
class Trial:
    epoch:int
    next_index:int=0
    spent:bool=False

    def observe(self,status,left,right):
        i=self.next_index
        if (self.spent or i>=len(LEVELS) or not status.valid(self.epoch) or
            not left.checked('A',self.epoch,i) or not right.checked('B',self.epoch,i)):
            self.spent=True
            return False
        self.next_index+=1
        return True

    def finish(self,status,cut_a,cut_b,source_off,now_ms):
        # Both series disconnects must read open before transfer. A failed
        # attempt consumes the request. The next epoch needs a fresh reset.
        ok=(not self.spent and self.next_index==len(LEVELS) and status.valid(self.epoch)
            and cut_a is True and cut_b is True and source_off is True and 11.<=now_ms<=12.)
        self.spent=True
        return ok

def pair(marks,channel,epoch):
    return [Reading(channel,epoch,i,m['end_ms'],tuple(m['span_V']),tuple(m['span_mA'])) for i,m in enumerate(marks)]

def accept(sequence,epoch,at_end,options):
    trial=Trial(epoch)
    for i in sequence:
        trial.observe(*i)
    result=trial.finish(at_end,**options)
    assert not trial.finish(Status(epoch),True,True,True,11.)
    return result
