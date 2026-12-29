"""Define the logical wet command. Isolate the audio mute from the PWM ramp."""
from dataclasses import dataclass
from itertools import product
from math import exp,log
import json
from pathlib import Path
import numpy as np
from pedal import REV,EX,ref,decode,TAG,plug

ARM=10
PERIOD=512
TIMES=(.047*.99*.9,.047,.047*1.01*1.1)
REARM=20
FAST_R=1800.
SWITCH_HI=5.
FAST_TAU=(FAST_R*1.01+SWITCH_HI)*1.1e-6


@dataclass
class Command:
    pending:str=''
    stable:int=0
    dry_age:int=0
    demand:int=0
    filtered:float=1.
    tau:float=.047
    enabled:bool=False

    def tick(self, *,expression,inserted,knob,wet,valid,rev_q,rails=True,alive=True):
        """One 1 ms sample. The latch and independent supply check remain external."""
        route='pedal' if expression and inserted else 'panel'
        if route=='pedal' and not valid:
            route='fault'
        if self.pending!=route:
            self.pending,self.stable=route,0
        self.stable=min(ARM,self.stable+1)
        if not rails or not alive:
            self.pending,self.stable='',0
            self.dry_age=0
        permit=rails and alive and rev_q and route!='fault'
        if not permit or not self.enabled:
            self.demand=0
            self.dry_age=min(REARM,self.dry_age+1) if rails and alive and route!='fault' else 0
            self.enabled=permit and self.dry_age>=REARM
        if self.enabled:
            self.dry_age=0
            self.demand=(wet if route=='pedal' else knob) if route!='fault' and self.stable>=ARM else 0
        assert 0<=self.demand<=PERIOD
        # Normalized wet VCA command is active low. Loss of power carries no analog guarantee.
        # Command switch selects the 1.8 k pull to VREF when the wet permit is absent.
        fast=(not self.enabled) or route=='fault'
        decay=FAST_TAU if fast else self.tau
        self.filtered=self.demand/512+(self.filtered-self.demand/512)*exp(-.001/decay)
        return dict(mode=route,settled=self.stable==ARM,count=self.demand,
             K3=bool(rails and rev_q),filter_wet_fraction=self.filtered,
             enable=self.enabled,fast=fast,cmd_V=5*(1-self.filtered) if rails else None)


def controls(tag,position,bad='healthy'):
    data=[np.array([n]) for n in (10000,5,1000,0,.1,0,2,47000,tag)]
    r,t,*_=plug(data[0],position,bad,*data[1:])
    return tuple(map(int,decode(round(r[0]*1023/5),round(t[0]*1023/5),tag)))


def audit():
    prior=json.loads((EX/'results/pedal-port-validation.json').read_text())
    out=[]
    for tag,row in product((0,TAG),prior['selector_states']):
        pot=row['panel_position']
        x=row['electrical_pedal_position']
        mode=row['toggle']=='expression'
        inserted=row['inserted']
        w,ok=controls(tag,x)
        req=dict(expression=mode,inserted=inserted,knob=ref.panel(pot),wet=w,valid=ok)
        test=Command(filtered=1.)
        for i in range(REARM):
            dry=test.tick(**req,rev_q=False)
            assert dry['fast'] and dry['count']==0 and not dry['K3']
        start=test.tick(**req,rev_q=True)
        assert abs(start['count']/512-row['wet_command'])<=.005
        kill=test.tick(**req,rev_q=False)
        assert kill['fast'] and kill['count']==0 and not kill['K3']
        out.append(dict(tag=tag,knob=pot,pedal=x,expression=mode,inserted=inserted,
                selected=start['mode'],count=start['count'],delta_to_CB450=start['count']/512-row['wet_command']))
    return out


def motion():
    rows=[]
    for tag,tau,p0,p1 in product((0,TAG),TIMES,(0,.5,1),(0,.5,1)):
        toe,ok=controls(tag,p1)
        jam,valid=controls(tag,p1,'short_tip_ring')
        state=Command(filtered=1.,tau=tau)
        ports=dict(knob=ref.panel(p0),wet=toe,valid=ok,expression=True,inserted=False,rev_q=False,alive=True)
        events={0:dict(rails=False),10:dict(rails=True),400:dict(rev_q=True),
                990:dict(inserted=True),992:dict(inserted=False),995:dict(inserted=True),
                1570:dict(wet=jam,valid=valid),1710:dict(wet=toe,valid=ok),
                2120:dict(wet=0,valid=False),2200:dict(inserted=False),
                2203:dict(inserted=True),2207:dict(inserted=False),
                2700:dict(rev_q=False),2703:dict(rev_q=True),3150:dict(alive=False),
                3152:dict(alive=True),3590:dict(rails=False,rev_q=False),3610:dict(rails=True)}
        log={}
        delta=0.
        for i in range(4020):
            ports.update(events.get(i,{}))
            before=state.filtered
            row=state.tick(**ports)
            delta=max(delta,abs(state.filtered-before))
            if not ports['rev_q'] or not ports['alive']:
                assert row['count']==0 and row['fast']
            if 990<=i<1004 or 2120<=i<2216 or (tag and 1570<=i<1729):
                assert row['count']==0,(tag,i,row)
            if 2700<=i<2719 or 3150<=i<3171:
                assert row['fast']
            if i in (400,989,990,1003,1004,1569,1570,1709,2119,2120,2215,2216,2699,
                     2700,2703,2718,2719,3149,3150,3170,3171,3590,4019):
                log[i]=row
        assert abs(log[1569]['filter_wet_fraction']-toe/512)<.001
        assert abs(log[2699]['filter_wet_fraction']-ref.panel(p0)/512)<.001
        assert log[4019]['cmd_V']>4.995
        rows.append(dict(tag=tag,tau_s=tau,panel=p0,pedal=p1,change_per_ms=delta,
                         traces=log if p0==0 and p1==1 else None))
    return rows


def interruption():
    tests=[]
    for period,tau in product((1,2,9,10,19,20,55),TIMES):
        state=Command(filtered=1.,enabled=True,tau=tau,stable=10,pending='pedal',demand=512)
        first=None
        for i in range(period+REARM+1):
            signal=state.tick(expression=True,inserted=True,knob=0,wet=512,
                        valid=i>=period,rev_q=True)
            if signal['enable']:
                first=i
                break
            assert not signal['count'] and signal['fast']
            last=signal['cmd_V']
        assert first==period+REARM-1 and last>4.995
        tests.append(dict(tau_s=tau,fault_ms=period,first_sample=first,previous_V=last))
    return tests


def filter_bounds():
    rows=[]
    for tau in TIMES:
        d=np.arange(1,512)/512
        cycle=1/31250
        a=np.exp(-d*cycle/tau)
        b=np.exp(-(1-d)*cycle/tau)
        ripple=5.25*(1-a)*(1-b)/(1-a*b)
        rows.append(dict(tau_s=tau,ripple_mVpp=float(1000*max(ripple)),duty_at_max=float(d[np.argmax(ripple)]),
               ramp10_90_ms=1000*tau*log(9),until_5mV_ms=1000*tau*log(5250/5),leftover_after_369ms_slow_mV=5250*exp(-.369/tau)))
    return rows


def quick():
    rows=[]
    for r,c,ron,i in product((.99,1.01),(.9,1.1),(0,SWITCH_HI),(1e-7,1e-6,3e-6)):
        resistance=FAST_R*r+ron
        error=resistance*i
        t=resistance*c*1e-6
        x=error+(5.25-error)*exp(-.001*(REARM-1)/t)
        rows.append(dict(load_A=i,resistance_ohm=resistance,uF=c,initial_mA=5250/resistance,
                    residual_mV=1000*x,inside=x<.005,
                    ms_to_5mV=1000*t*log((5.25-error)/(.005-error)) if error<.005 else None))
    assert all(r['inside']==(r['load_A']<=1e-6) for r in rows)
    return dict(rows=rows,max_first_mA=max(r['initial_mA'] for r in rows),
                worst_clear_ms=max(r['ms_to_5mV'] for r in rows if r['inside']),
                worst_residual_mV=max(r['residual_mV'] for r in rows if r['inside']),
                charge_uC=5.25*1.1,normal_leakage_for_5mV_nA=5e6/(47000*1.01+10))


if __name__=='__main__':
    summary=dict(hardware_verified=False,mechanical_release_verified=False,arm_ms=ARM,dry_before_enable_ms=REARM,
        fast=quick(),interruptions=interruption(),static=audit(),transitions=motion(),filter_bounds=filter_bounds(),
        method='One sample per millisecond. Start at the worst filter voltage. Require ten identical route samples. A bad expression ring requests dry immediately. Select VREF5 through 1.8 k on permit loss. Reconnect the 47 k command path after the wet request clears. The 1 uF filter stays connected to the VCA. Count only healthy reference time. Override the final selection in hardware. Keep K3 independent of the software watchdog.',
        limits='Behavioral target including a reference switch. No compiled MCU program or propagation, relay motion, ADC timing, real contact, reference-loss recovery or audible-click claim. REV_Q is the debounced latch state. External rails must reset REV_Q to zero.')
    print(len(summary['static']),len(summary['transitions']),summary['fast']['worst_clear_ms'],summary['fast']['worst_residual_mV'],flush=True)
    (REV/'evidence/selector.json').write_text(json.dumps(summary,allow_nan=False,indent=2)+'\n')
