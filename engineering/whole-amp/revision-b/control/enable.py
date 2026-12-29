"""Monitor the receiving end of the gate-enable wire through channel C on both isolators."""
import json
from pathlib import Path
from hashlib import sha256
from itertools import product
import sys
from unittest.mock import patch

REV=Path(__file__).resolve().parents[1]
AUX=REV.parent/'aux-supply'
sys.path.insert(0,str(AUX/'tools'))
import check_return_gate_timer_replay as replay
from check_return_gate_timer_replay import gate,read,echo
OLD=read('return-gate-timer-replay.json')
SENSE=read('return-dual-gate-sense.json')
LOCAL=read('return-gate-brownout.json')
AUDIO=LOCAL['candidate']['unchanged_central_path_estimate_us']
GATE_R=34800.
TAP_R=330000.
COMBINED=1/(1/GATE_R+1/TAP_R)
CENTRAL_PULL=200000.
LOGIC_GUARD=.050
CONTROL=3.45


def capture(lib,prior,inject=True):
    orig=gate.prev.spice.load
    hashes=[]
    def adjust(d):
        edge='CLenable enable 0 1.5e-10'
        assert d.count(edge)==1
        d=d.replace(edge,'CLenable enable 0 2.5e-10')
        if inject:
            # 0.5 uA gate plus 1 uA C input. Push high during a falling transition.
            d=d.replace('.end\n','Ileak 0 enable 1.5u\n.end\n') if '.end\n' in d else d.replace('.end','Ileak 0 enable 1.5u\n.end')
            assert d.count('Ileak 0 enable 1.5u')==1
        hashes.append(sha256(d.replace(str(lib),'TLV4041R1.lib').encode()).hexdigest())
        orig(d)
    both=[]
    with patch.object(gate,'ENABLE_PULL',COMBINED if inject else 30100.),patch.object(gate.prev.spice,'load',adjust):
        for key in ('coarse','fine'):
            p=prior[key]
            a=gate.trace(lib,LOCAL,p['fault'],p['cap_F'],p['sense_pF'],p['local_V'],p['max_step_us']*1e-6)
            a['net_sha256']=hashes[-1]
            both.append(a)
    estimates=[]
    for lane in ('ready_us','enable_us'):
        low=[a[lane] for a in both]
        if None not in low:
            estimates.append(max(low)+abs(low[0]-low[1]))
        else:
            assert low[0] is low[1] is None
    assert estimates
    return dict(coarse=both[0],fine=both[1],permission_us=min(estimates)+AUDIO+LOGIC_GUARD)


def timing():
    trial=[]
    for pf in (100,150,250,500,1000,2200):
        # Before the single gate lead breaks, both local resistors share the enable node.
        down=gate.open_time(COMBINED,1.5e-6,pf,gate.GATE_LOW,2.52)
        direct=down+AUDIO+LOGIC_GUARD
        for edges in range(4):
            t=down+OLD['worst_clock_gated_us'][edges]-OLD['worst_enable_us']
            trial.append(dict(pF=pf,extra_edges=edges,direct_us=direct,timer_by_itself_us=t,
                  earliest_us=min(t,direct),direct_in_budget=direct<=100,timer_in_budget=t<=100))
    local=gate.open_time(TAP_R,1e-6,15,.6,2.52)+AUDIO+LOGIC_GUARD
    remote=gate.open_time(CENTRAL_PULL,.5e-6,15,.75,CONTROL)+AUDIO+LOGIC_GUARD
    # A break on the small C pin track that leaves channel C high is still timer-dependent.
    # Retain this fault separately. A 15 pF pin stub is a routing constraint.
    stub=gate.open_time(GATE_R,.5e-6,15,.6,2.52)
    stub_times=[stub+x-OLD['worst_enable_us'] for x in OLD['worst_clock_gated_us']]
    assert local<100 and remote<100 and stub_times[2]<100<stub_times[3]
    return trial,dict(local_sense_open_us=local,OUTC_path_open_us=remote,only_gate_pin_open_us=stub_times,
        ready_wire_open_us=OLD['direct_ready_open_250pF_us']+LOGIC_GUARD)


def load():
    before=SENSE['local_supply']['minimum_shunt_at_floor_A']
    after=before-(1/COMBINED-1/33200)*2.52/.99-1e-6
    # Channel C was inactive. Use one rare state change and test a separate 5 uA allowance.
    spare=after-80e-6
    assert spare>0
    extra=2*(CONTROL/(.99*CENTRAL_PULL)+.5e-6+1e-6)
    return dict(shunt_A_at_15p75V=after,spare_A=spare,added_5uA_ok=spare>=5e-6,
        central_added_static_A=extra,old_central_A=OLD['central_branch_A'],
        local_extra_input_A=1e-6,minimum_required_A=80e-6,
        empty_divider_fault_A=SENSE['local_supply']['empty_with_one_top_short_at_20V_A'])


def logic():
    tests=[]
    for a,b,x,y,t1,t2,armed in product((0,1),repeat=7):
        old=bool(a and b and t1 and t2 and armed)
        left=bool(a and x)
        right=bool(b and y)
        ok=left and right and bool(t1 and t2 and armed)
        assert ok==all([a,b,x,y,t1,t2,armed])
        tests.append((old,ok))
    return dict(states=len(tests),old_permit=sum(a for a,b in tests),
                 new_permit=sum(b for a,b in tests),alias_count=sum(a and not b for a,b in tests))


def main(folder):
    lib=(folder/'TLV4041R1.lib').resolve()
    assert gate.prev.digest(lib)==gate.prev.MODEL_HASH
    original=SENSE['cases']
    ref=capture(lib,original[0],False)
    assert abs(ref['fine']['enable_us']-OLD['analog'][0]['fine']['enable_us'])<1e-6
    assert abs(ref['fine']['ready_us']-OLD['analog'][0]['fine']['ready_us'])<1e-6
    rows=[]
    print('comparator pairs',len(original),flush=True)
    for i,base in enumerate(original):
        rows.append(capture(lib,base))
        if i%10==0:print(i,rows[-1]['permission_us'],flush=True)
    traces,opens=timing()
    power=load()
    stop=max(r['permission_us'] for r in rows)
    actual=max(r['earliest_us'] for r in traces if r['pF']<=250)
    assert stop<100 and actual<100 and opens['ready_wire_open_us']<100
    design=[]
    for r in (30100.,32400.,33200.,34000.,34800.,35700.,36500.,37400.):
        eff=1/(1/r+1/TAP_R)
        wire=gate.open_time(eff,1.5e-6,250,gate.GATE_LOW,2.52)
        alt=wire+OLD['worst_clock_gated_us'][2]-OLD['worst_enable_us']
        reserve=SENSE['local_supply']['minimum_shunt_at_floor_A']-(1/eff-1/33200)*2.52/.99-1e-6
        design.append(dict(local_ohm=r,effective_ohm=eff,shunt_A=reserve,direct_us=wire+AUDIO+LOGIC_GUARD,timer_only_two_us=alt,
                           added_5uA_and_two_late=reserve>85e-6 and alt<100))
    assert power['added_5uA_ok'] and next(z for z in design if z['local_ohm']==GATE_R)['timer_only_two_us']<100
    data=dict(comparison=design,hardware_verified=False,original_rerun=ref,model_sha256=gate.prev.digest(lib),
       source='https://www.ti.com/lit/zip/SNVMC86',output_R_ohm=CENTRAL_PULL,
       pulldowns_ohm=[GATE_R,TAP_R,COMBINED],logic=logic(),supply=power,
       falling_cases=rows,open_wire=traces,branch_faults=opens,max_falling_us=stop,max_within_250pF_us=actual,
       clock_unchanged=OLD['width_at_0p2percent_us'],path_allowance_us=AUDIO,added_gate_us=LOGIC_GUARD,
       method='Use low-default ISO7041F pin 5 from clock-enable pin 6 on the local SN74AUP1G97. Read pin 12 centrally. Require local READY and ENABLE at separate central AND gates before the earlier READY and both timers can permit RUN. Keep a separate clock channel and the original timers. Keep the taps at the receiving end.',
       exclusions='No response guarantee for arbitrary late edges combined with a broken sense stub, package or isolator failure. Verify actual power, slow edges, total capacitance, both propagation paths, latching, reserve and actual shunt currents. Comparator transients use a nominal vendor propagation model plus the late trip shift.')
    print(power,opens,stop,actual,flush=True)
    (REV/'evidence/enable.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]))
