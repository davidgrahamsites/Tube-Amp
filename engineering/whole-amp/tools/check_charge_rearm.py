"""Executable restart interlock specification. Samples are tagged by the acquisition clock."""
from dataclasses import dataclass, replace
from itertools import product
import json

from check_charge_agreement import decide, SIM


@dataclass(frozen=True)
class Reading:
    epoch: int
    cycle: int
    start_s: float
    end_s: float
    peak: float


class Rearm:
    def __init__(self, frequency):
        self.period = 1/frequency
        self.epoch = 0
        self.trip = False
        self.loss()

    def loss(self):
        self.epoch += 1
        self.coils = 0
        self.due = None
        self.first_clock = None
        self.recovered = None

    def restore(self, when):
        if self.recovered is None and not self.trip:
            self.recovered = when
            self.due = when+1.5

    def tick(self, when):
        if self.due is not None and when>self.due+self.period+.0001:
            self.deny()

    def deny(self):
        self.loss()
        self.trip = True

    def clock(self, now, cycle, current, voltage, small_half, gain=1):
        self.tick(now)
        if self.due is None or now<self.due-1e-9:
            return
        # This rising strobe comes from a just-completed hardware acquisition.
        # It is independent of the stage request. A held-high clock adds no edge.
        capture_after = self.recovered if self.coils==0 else self.first_clock+.006
        fresh = all(r.epoch==self.epoch and r.cycle==cycle and r.start_s>=capture_after
                    and .95*self.period<=r.end_s-r.start_s<=1.05*self.period
                    and 0<=now-r.end_s<=.0001
                    for r in (current,voltage,small_half))
        # The two peak channels and the half-cycle pulse witness use the same
        # capture gates. They must cover the same physical interval.
        aligned = len({(r.start_s,r.end_s) for r in (current,voltage,small_half)})==1
        mark = dict(peak_A=current.peak,peak_V=voltage.peak,small_half_A=small_half.peak)
        if not (fresh and aligned and decide(mark,self.coils,gain)['always']):
            self.deny()
            return
        self.coils += 1
        if self.coils==1:
            self.first_clock=now
            self.due=max(self.recovered+3,now+1.5)
        else:
            self.due=None


def samples(state, mark, end, cycle):
    head=(state.epoch,cycle,end-state.period,end)
    return [Reading(*head,mark['peak_A']),Reading(*head,mark['path_peak_V']),
            Reading(*head,min(mark['negative_half_A'],mark['positive_half_A']))]


def challenge(row, fault, stage):
    freq=60 if row['nominal_V']==120 else 50
    state=Rearm(freq)
    state.restore(0.)
    saved=samples(state,row['commands'][stage],(stage+1)*1.5,round((stage+1)*1.5*freq))
    # An interrupted run had already closed both contacts. Loss removes both.
    for n,m in enumerate(row['commands'],1):
        at=1.5*n
        cycle=round(at*freq)
        state.clock(at,cycle,*samples(state,m,at,cycle))
    assert state.coils==2
    state.loss()
    assert state.coils==0
    origin=4.
    state.restore(origin)
    if stage:
        at=origin+1.5
        state.clock(at,round(1.5*freq),*samples(state,row['commands'][0],at,round(1.5*freq)))
        assert state.coils==1
    due=state.due
    seq=round((due-origin)*freq)
    reads=samples(state,row['commands'][stage],due,seq)
    if fault=='early_request':
        state.clock(due-.005,seq,*samples(state,row['commands'][stage],due-.005,seq))
        assert state.coils==stage
        state.tick(due+state.period+.0002)
    elif fault=='no_clock':
        state.tick(due+state.period+.0002)
    else:
        if fault=='prior_epoch_current':
            reads[0]=saved[0]
        elif fault=='previous_voltage_cycle':
            reads[1]=replace(reads[1],cycle=seq-1)
        elif fault=='stale_both_channels':
            reads=saved
        elif fault=='partial_window':
            reads=[replace(r,start_s=r.end_s-state.period/2) for r in reads]
        elif fault=='expired_cycle':
            reads=[replace(r,start_s=r.start_s-.001,end_s=r.end_s-.001) for r in reads]
        elif fault=='skewed_witness':
            reads[2]=replace(reads[2],start_s=reads[2].start_s+.00001)
        elif fault=='loss_before_clock':
            state.loss()
            state.restore(due)
        elif fault=='missing_half':
            reads[2]=replace(reads[2],peak=0)
        state.clock(due,seq,*reads,gain=.5 if fault=='half_voltage' else 1)
    if fault=='working':
        assert state.coils==stage+1 and not state.trip
    else:
        assert state.coils==0
        if fault!='loss_before_clock':
            assert state.trip
            state.restore(due+1.)
            assert state.due is None
    return dict(coils=state.coils,primary_trip_requested=state.trip)


if __name__=='__main__':
    refs=json.loads((SIM/'charge-winding-permit.json').read_text())['rows']
    faults=('working','prior_epoch_current','previous_voltage_cycle','stale_both_channels',
            'partial_window','expired_cycle','skewed_witness','loss_before_clock','missing_half',
            'early_request','no_clock','half_voltage')
    rows=[]
    for idx,row in enumerate(refs):
        if row['current_block_step'] is not None:
            continue
        for fault,stage in product(faults,(0,1)):
            result=challenge(row,fault,stage)
            rows.append(dict(reference=idx,stage=stage+1,fault=fault,**result))
    assert len(rows)==32*len(faults)*2
    (SIM/'charge-rearm.json').write_text(json.dumps(dict(checkpoint='CB-286',rows=rows,
        scope='Timed reference logic, stored circuit peaks and injected acquisition metadata. ADC, primary disconnect and B+ are not co-simulated here.',
        hardware_verified=False),indent=1)+'\n')
