"""Adapt each CB-355 input privately. Include both floating-reference currents."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from math import isclose
import sys
from divider import ph,UPPER,LOWER
from rails import T,REFERENCE,ADJ,DRIFT,LOAD,CEILING
import check_preamp_detector_regulation as prior
from passive_tail import rl
PICKUP=(rl.old.HIGH+rl.old.LOW)*(1+rl.old.RTOL)/2.
PEDESTAL=rl.old.REF+rl.old.RERR+rl.old.LOW*(1+rl.old.RTOL)*rl.old.LEAK
assert (PICKUP,PEDESTAL)==(6027278.75,1.6605014375)
LINK_MAX=10500.

HD,SIM,series=prior.HD,prior.SIM,prior.series
FIXTURE=SIM/'preamp-detector-regulation.json'
BEFORE=ph.read(FIXTURE)
BASE=prior.base_config(ph.read(HD/'detector-contract.json'))
CONTRACT=ph.read(HD/'series-contract.json')
RESET=ph.read(HD/'reset-contract.json')
SENSE=(RESET['sense_upper_ohm']+RESET['sense_lower_ohm'],1186200.)
OLD=BASE['topology']['heater_divider_ohm']
KCL=CONTRACT['output_KCL_tolerance_A']
assert list(SENSE)==BEFORE['readback_ohm'] and OLD==78000
assert len(BEFORE['rows'])==1440 and not BEFORE['failed_cases']
assert LOAD==CONTRACT['minimum_regulator_output_A']
assert min(x['regulator_current_A']for x in BEFORE['rows'])>.00548

def configuration(heater,down=False,upper=UPPER,lower=LOWER,pickups=False,leak=0.,bias=1.,bleed=None):
    result=deepcopy(BASE)
    result.update(extra_monitors=pickups,upward_leakage=leak,gate_factor=bias,extra_bleed=bleed)
    result['topology']['heater_divider_ohm']=heater
    for i,key in enumerate(('low','nominal','high')):
        sign=(1,0,-1)[i]
        factor=1.+(-DRIFT if down and i==0 else DRIFT if i==2 else 0.)
        result['profiles'][key].update(rset=upper*(1+sign*T),rlow=lower*(1-sign*T),
                  vref=REFERENCE[i]*factor,iadj=ADJ[i]*factor)
    return result

def build(row,base):
    config=deepcopy(CONTRACT)
    config['topology']['preload_ohm']=row['resistance_ohm']
    if base.get('gate_factor',1.)!=1.:config['topology']['gate_bias_total_each_ohm']*=base['gate_factor']
    sensitivity=config['sensitivity'][row['sensitivity_index']]
    raw=row['raw_V']
    switch=row['cutoff_ohm']
    net=series.build(config,base,vin=raw,profile=row['profile'],cold=row['cold'],
               fault=row['pass_fault'],sensitivity=sensitivity,preload=True,seed=True)
    supply=f'VIN IN 0 {raw}\n'
    assert net.count(supply)==net.count('\n.end\n')==1
    net=net.replace(supply,f'VIN RAW 0 {raw}\nRcut RAW IN {switch:g}\n')
    net=net.replace('\n.end\n',f'\nRoldSense OUT 0 {SENSE[0]:g}\nRcutSense OUT 0 {SENSE[1]:g}\n.end\n')
    if base.get('extra_monitors'):
        # Two 12.02 MΩ paths per node in parallel. R17 joins the nodes.
        # The source stays at the upper limit for the least added load.
        net=net.replace('\n.end\n',f'\nVped p 0 {PEDESTAL}\nRmon OUT p {PICKUP}\nRearly OUT p {PICKUP+LINK_MAX}\n.end\n')
    if base.get('extra_bleed'):
        net=net.replace('\n.end\n',f"\nRextra OUT 0 {base['extra_bleed']}\n.end\n")
    if base.get('upward_leakage',0.):
        net=net.replace('\n.end\n',f"\nIerr 0 OUT {base['upward_leakage']}\n.end\n")
    sha=sha256(net.encode()).hexdigest()
    if base is BASE:assert sha==row['deck_sha256']
    return net,config,sensitivity,sha

def point(row,base):
    net,c,s,sha=build(row,base)
    sp=series.p.sp
    try:
        data=series.p.op(net,series.NODES)
        meas=series.measure(data,c,base,row['profile'],row['cold'],s,True)
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    # series.measure includes the old 78 kΩ branch. Replace its conductance
    # in the residual and count both retained overvoltage sense strings.
    heater=base['topology']['heater_divider_ohm']
    v=data['out']
    error=meas['output_KCL_A']-v*(sum(1/k for k in SENSE)+1/heater-1/OLD)
    extra_pickups=(v-PEDESTAL)*(1/PICKUP+1/(PICKUP+LINK_MAX))if base.get('extra_monitors')else 0.
    if base.get('extra_bleed'):extra_pickups+=v/base['extra_bleed']
    extra_pickups-=base.get('upward_leakage',0.)
    error-=extra_pickups
    setup=base['profiles'][row['profile']]
    top=(v-data['adj'])/setup['rset']
    fixed=v*(1/row['resistance_ohm']+1/heater+sum(1/k for k in SENSE))
    extra=0. if row['cold'] else v/36200
    floating=sum((data['in']-data[ref])/c['topology']['gate_bias_total_each_ohm']+
          (data[gate]-data[ref])/c['topology']['gate_resistor_each_ohm']
           for gate,ref in (('g','gref'),('g2','gref2')))
    current=meas['regulator_output_A']
    assert abs(current+floating-fixed-extra-top-extra_pickups)<KCL and abs(error)<KCL
    delta=meas['regulator_delta_V']
    gate=max(abs(x)for x in meas['gate_source_V'])
    conditions=dict(load=current<LOAD,output=v>=CEILING,gate=gate>=20,
                    differential=delta>40,dropout=delta<3)
    return dict(detector=row['detector'],raw_V=row['raw_V'],cold=row['cold'],
         profile=row['profile'],pass_fault=row['pass_fault'],sensitivity=row['sensitivity_index'],
         switch_ohm=row['cutoff_ohm'],heater_ohm=heater,preload_ohm=row['resistance_ohm'],
         upper_A=top,ground_load_A=fixed,warm_load_A=extra,other_feed_A=floating,extra_return_A=extra_pickups,
         kcl_A=error,output_V=v,regulator_A=current,drop_V=delta,max_gate_V=gate,
         current_margin_A=current-LOAD,
         parameters=setup,flags=[k for k,bad in conditions.items()if bad],deck=sha)

def target():
    tight=min(BEFORE['rows'],key=lambda d:d['regulator_current_A'])
    ctrl=point(tight,BASE)
    assert isclose(ctrl['regulator_A'],tight['regulator_current_A'],abs_tol=1.e-10)
    return tight

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    critical=target()
    for heater,down in ((OLD,False),(2e5/3,False),(70000,False),(70000,True)):
        q=point(critical,configuration(heater,down))
        print('regulator.py',heater,down,q['regulator_A'],q['drop_V'],q['flags'],q['kcl_A'])
