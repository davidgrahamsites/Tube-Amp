"""Check capture of a short veto between controller samples with two physical flip-flops."""
from hashlib import sha256
from itertools import product
import json
from math import ceil, floor
from pathlib import Path


SIM = Path(__file__).resolve().parents[1]/'simulation'


def samples(start, stop, rate, phase, guard=1e-6):
    # Events are half-open. Exclude samples within 1 us of either changing edge.
    return max(0, ceil((stop-guard)*rate-phase)-ceil((start+guard)*rate-phase))


def stretched_interval(start,width,period,skip_first=False):
    end = start+width
    # The asynchronous clear covers both flops. On release the first legal
    # positive edge clocks 1 into A; only the following edge can clock 1 into B.
    first = ceil(end/period)*period
    if skip_first:
        first += period
    q1=q2=False
    edges=[]
    for clock in (first,first+period):
        q1,q2=True,q1
        edges.append(dict(time_s=clock,first=q1,second=q2))
    assert not edges[0]['second'] and edges[1]['second']
    return edges


def replay_edges(clocks,pulses):
    first=second=True
    valid=True
    events=[(at,'clock') for at in clocks]
    events.extend((at,kind) for lo,hi in pulses for at,kind in ((lo,'veto'),(hi,'release')))
    states=[]
    for at,kind in sorted(events):
        if kind=='veto':
            valid=first=second=False
        elif kind=='release':
            valid=True
        elif valid:
            first,second=True,first
        states.append((at,second))
    return states


def main():
    inputs = [SIM/'preamp-restart-time.json', SIM/'preamp-low-sense.json', SIM/'preamp-monitor-ready.json']
    timing,charge,monitor = [json.loads(p.read_text()) for p in inputs]
    assert monitor['margin_over_rebound_full_window_V']>0
    minimum_pulse = 1e-6
    latency = 2e-6  # allocated raw-valid falling edge to Q2/receiver assertion
    rate = timing['nominal_sample_rate_Hz']
    rows = []
    for selector,nominal in ((120,60),(220,50)):
        for line,clock in product((.95,1.,1.05),(.99,1.,1.01)):
            period=1/(line*nominal)
            count=raw_misses=0
            min_samples=10**8
            min_time=1.
            longest=0.
            for width,fraction,phase,skip in product((minimum_pulse,8e-6,25e-6,.001),
                    (0.,.00001,.25,.5,.9999), (0.,.25,.5,.75),(False,True)):
                # Exercise release either side of a physical mains edge.
                end = (2+fraction)*period
                start=end-width
                edges=stretched_interval(start,width,period,skip)
                stop=edges[-1]['time_s']
                shortest_seen=stop-(start+latency)
                visible=samples(start+latency,stop,rate*clock,phase)
                min_time=min(min_time,shortest_seen)
                min_samples=min(min_samples,visible)
                longest=max(longest,stop-start)
                count+=1
                if samples(start,start+width,rate*clock,phase,guard=0.)==0:
                    raw_misses+=1
                assert visible>=500 and shortest_seen>=period-latency-1e-12
            rows.append(dict(selector_V=selector,heater_Hz=line*nominal,sample_rate_Hz=rate*clock,
                             runs=count,unobservable_at_raw_input=raw_misses,
                             shortest_visible_veto_s=min_time,minimum_stable_samples=min_samples,
                             longest_simulated_veto_s=longest))
    # A second asynchronous event between the two recovery clocks erases A again.
    faults=[]
    for hz in (50.,60.,63.,52.5):
        p=1/hz
        clocks=[i*p for i in (3,4,5)]
        pulses=[(2.4*p,2.4*p+minimum_pulse),(3.5*p,3.5*p+minimum_pulse)]
        single=replay_edges(clocks,pulses[:1])
        double=replay_edges(clocks,pulses)
        missing=replay_edges([],pulses[:1])
        held=replay_edges(clocks,[(2.4*p,6*p)])
        assert min(t for t,q in single if q)==4*p
        assert min(t for t,q in double if q)==5*p
        assert not any(q for _,q in missing+held)
        faults.append(dict(heater_Hz=hz,one_veto=single,two_veto=double,absent_heater=missing,held_invalid=held))
    assert latency<charge['end_to_end_clear_limit_s']
    result=dict(checkpoint='CB-356',hardware_verified=False,flops='SN74HC74N',
                readback_buffer='SN74LVC1G17DBVR',capture_minimum_invalid_s=minimum_pulse,
                clear_input_datasheet_min_s_at_4p5V=25e-9,allocated_receiver_assert_s=latency,
                remaining_end_to_end_budget_s=charge['end_to_end_clear_limit_s']-latency,
                cases=rows,repeat_faults=faults,total=sum(r['runs'] for r in rows),
                input_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in inputs},
                sources=['https://www.ti.com/lit/ds/symlink/sn74hc74.pdf',
                         'https://www.ti.com/lit/ds/symlink/sn74lvc1g17.pdf'],
                scope='Event model resets both flip-flops asynchronously and clocks them from the physical '
                      'positive heater phase. Clock phase, converter phase, pulse width and a lost first '
                      'recovery edge are varied. Times assume a powered valid circuit. Receiver pulse width, '
                      'noise, recovery/removal and metastability are physical acceptance checks. Excursions '
                      'shorter than the stated pulse at the clear pins are outside this digital guarantee.')
    (SIM/'preamp-restart-capture.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
