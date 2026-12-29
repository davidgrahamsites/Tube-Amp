"""Verify original shared failures, replays, timing budgets and the new adverse controls."""
from pathlib import Path
from hashlib import sha256
import sys,json
import watchdog as w
import witness,challenge
from watchdog import D,E
from front_end import evaluate
from pole_check import simulate

def calculate():
    d=evaluate()
    events=w.replay(d)
    tests=w.timing()
    sim=[simulate(d['rails'],dt) for dt in (10,2)]
    # Worst active detection, 1 us for logic/isolator, an extra 3 us on open lines,
    # 15 counter periods, two synchronizer cycles and two sampling/uncertainty periods.
    upper=5.1+1+3+19/1.8
    assert upper<20 and max(t['open_link_us']for t in sim)<1
    narrow=.45/.44-1/1.8
    assert narrow>.46
    # A 3% low private reference can leave a 3.11605 V rail falsely clear.
    ref=2.048*.97
    mid=ref/2
    diff=11*(3.11605/3.1-mid)
    assert diff>.020 and d['guard_window']['low']['max_V']+.020<mid<d['guard_window']['high']['min_V']-.020
    assert ref/1.715+.02<1.25<ref/1.562-.02
    drift=dict(reference_V=ref,mid_V=mid,logic_input_V=3.11605,logic_overdrive_V=diff,wrongly_enabled=True)
    power=dict(sections_mA=5*2.6,comparators_mA=10*.065,reference_and_divider_mA=2.5,
        amplifier_feedback_mA=1.5,logic_and_link_mA=15)
    load=sum(power.values())
    assert load<35
    allowance=dict(trial_mA=power,total_mA=load,allowed_mA=35,
        hold_ms=4.7*(18.508106-.8-5)/35,heat_W=.035*(26.4-3.234))
    # Revised monitor includes two witness buffers and two extra gain sections.
    revised=dict(sections_mA=9*2.6,comparators_mA=12*.065,reference_and_divider_mA=3.,
        amplifier_feedback_mA=1.5,logic_and_link_mA=15.)
    allocated=sum(revised.values())
    assert allocated<45
    # Receiver captures a response before the next sample. This is an interface requirement.
    settle=1/2.2-.300-.100
    assert settle>.05
    upgrade=dict(reference=witness.evaluate(),logic=challenge.control_replay(d),link=challenge.timed(),
        clock=challenge.monitor(),elapsed_limit_us=20,clock_setup_margin_us=settle,
        trial_mA=revised,total_mA=allocated,allowed_mA=45,hold_ms=4.7*(18.508106-.8-5)/45,
        heat_W=.045*(26.4-3.234))
    files=[*sorted(D.glob('*.py')),D.parent/'evidence/reset.json',D.parent/'dual.py',D.parent/'reset_check.py']
    return dict(task='FB-509 and FB-511',upgrade=upgrade,hardware_verified=False,logic=events,watch=tests,pickups=d,analog_check=sim,
        timing_limit_us=20,conditional_total_us=upper,sampling_slack_us=narrow,
        drift_adverse=drift,other_controls=w.negatives(),guard_power=allowance,
        sha256={str(p.relative_to(D.parent)):sha256(p.read_bytes()).hexdigest()for p in files})
if __name__=='__main__':
    result=calculate()
    path=E/'guard.json'
    if sys.argv[1:]==['--record']:path.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    assert result==json.loads(path.read_text())
    print('140 controls, 50 recovered given visible losses, 280 single faults, 11520 phase cases')
    print('32768 rail combinations, 128 window corners, 2 ngspice checks')
    print(result['conditional_total_us'],result['analog_check'],result['other_controls'])

