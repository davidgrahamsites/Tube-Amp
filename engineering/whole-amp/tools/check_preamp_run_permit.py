"""Check independent startup qualification, brownout and rearm of the preamp switch."""
from itertools import product
import json

from check_preamp_local_cut import SIM
from check_return_contact_drive import latch_sequence


def monitor_intervals(start, drop, recovery, release, assertion):
    intervals=[(start+release,1.)]
    if drop is not None:
        intervals=[(start+release,drop+assertion),(recovery+release,1.)]
    return intervals


def replay(case, release, assertion, reference_start):
    drop=.140
    recovery=.145
    clock=[(.002,.004),(.105,1.)]
    faulted={'raw_loss':'raw','reference_loss':'ref','logic_loss':'logic',
             'fresh_rearm':'raw','overvoltage':'pre','clock_during_fault':'pre'}
    failed=faulted.get(case)
    if case=='held_at_boot':
        clock=[(0.,1.)]
    elif case=='clock_during_fault':
        clock=[(.105,.120),(.141,1.)]
    elif case=='fresh_rearm':
        clock=[(.105,.115),(.141,.144),(.195,1.)]
    start_times={'raw':.008,'logic':.012,'ref':reference_start,'pre':0.}
    guards={}
    for name,at in start_times.items():
        d=drop if name==failed else None
        delay=0. if name=='pre' else release
        fall=3e-6 if name=='pre' else assertion
        guards[name]=monitor_intervals(at,d,recovery,delay,fall)
    times={0.,.30}
    for pairs in [*guards.values(),clock]:
        times.update(t for pair in pairs for t in pair if t<.30)
    points=sorted(times)
    def active(intervals,t):
        return any(lo<=t<hi for lo,hi in intervals)
    ready=[all(active(v,t) for v in guards.values()) for t in points]
    clocks=[active(clock,t) for t in points]
    # Direct clock and D high. Never gate the clock with readiness: clearing
    # an inhibit while a request is held high must not create a rising edge.
    q=latch_sequence([(not ok,ck,True) for ok,ck in zip(ready,clocks)])
    enables=[ok and value for ok,value in zip(ready,q)]
    edges=[(t,on) for i,(t,on) in enumerate(zip(points,enables)) if i==0 or on!=enables[i-1]]
    rises=[t for t,on in edges if on]
    expected=[] if case=='held_at_boot' else [.105]
    if case=='fresh_rearm':
        expected.append(.195)
    assert rises==expected,(case,edges)
    assert all(not on or ok for on,ok in zip(enables,ready))
    if failed:
        assert any(not on and drop<=t<=drop+assertion+1e-12 for t,on in edges)
    return dict(case=case,release_s=release,sense_assertion_trial_s=assertion,
                reference_above_threshold_at_s=reference_start,edges_s_and_enable=edges)


def main():
    driver=json.loads((SIM/'preamp-cut-driver.json').read_text())
    thresholds=[]
    for fh,fl,ft,ib in product((-.005,.005),(-.005,.005),(-.02,.02),(-25e-9,25e-9)):
        top,bottom=486e3*(1+fh),10e3*(1+fl)
        thresholds.append(.405*(1+ft)*(1+top/bottom)+ib*top)
    raw_low,raw_high=min(thresholds),max(thresholds)
    raw_rise_upper=raw_high*1.03
    logic_fall=[3.07*(1+e) for e in (-.015,.015)]
    ref_fall=[2.33*(1+e) for e in (-.015,.015)]
    assert raw_rise_upper<23.08
    assert logic_fall[1]*1.025<3.3*.98 and ref_fall[1]*1.025<2.5*.998
    hold=4.7e-6*(.95*raw_low-.8-5)/driver['allocated_added_24V_A']
    worst_off=100e-6+sum(driver['timing_trial_s'].values())
    assert hold>worst_off
    cases=('normal','held_at_boot','raw_loss','reference_loss','logic_loss','overvoltage',
           'clock_during_fault','fresh_rearm')
    trials=[replay(*j) for j in product(cases,(.012,.028),(20e-6,100e-6),(.015,.065))]
    result=dict(checkpoint='CB-340',hardware_verified=False,rows=trials,
                supervisors=['TPS3808G01DBVR','TPS3808G33DBVR','TPS3808G25DBVR'],
                storage='SN74LVC1G74DCUR',open_drain_buffer='SN74LVC1G07DBVR',
                enable_gate='SN74LVC1G08DBVR',raw24_fall_V=[raw_low,raw_high],
                raw24_rise_upper_V=raw_rise_upper,logic_fall_V=logic_fall,
                reference_presence_fall_V=ref_fall,logic_rise_upper_V=logic_fall[1]*1.025,
                reference_presence_rise_upper_V=ref_fall[1]*1.025,allocated_hold_s=hold,
                maximum_loss_to_off_trial_s=worst_off,
                sources=['https://www.ti.com/lit/ds/symlink/tps3808.pdf','https://www.ti.com/lit/ds/symlink/sn74lvc1g74.pdf',
                         'https://www.ti.com/lit/ds/symlink/sn74lvc1g07.pdf','https://www.ti.com/lit/ds/symlink/sn74lvc1g08.pdf'],
                scope='Timed truth table with a valid powered supervisor and monotone threshold transitions. '
                      '20 us supervisor assertion is typical under a 5% sense step; 100 us is a trial, not a guaranteed maximum. '
                      'Clock edges are away from reset release. Reference presence does not verify 2.5 V accuracy. '
                      'An abrupt short of the held 3.3 V rail may invoke the separate driver supply-loss behavior.')
    (SIM/'preamp-run-permit.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
