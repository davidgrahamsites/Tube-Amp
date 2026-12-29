"""Calculate the cold-start shutdown override. No claim about hot restart sequencing."""
from itertools import product
from pathlib import Path
import math, json, sys
from pins import K, ROOT, digest

def run():
    c=json.loads((K/'evidence/identity.json').read_text())['components']
    assert c['U26']['pins']['10']==c['R141']['pins']['1']=='SDCMD'
    assert c['R142']['pins']['2']==c['U11']['pins']['5']=='SD_S'
    new=['U29','C151','R271','R272','R273']+[f'R{i}' for i in range(221,229)]
    assert not set(new).intersection(c)
    items={'U29':('U3',['SAFE','GND','SENSE3','GND','VP','NC']),
           'C151':('C124',['VP','GND']),'R221':('R3',['SDCMD','SD_LIM']),
           'R271':('R1',['SD_LIM','SAFE']),'R272':('R9',['VP','FAULT_PULL']),
           'R273':('R1',['SAFE','CHECKED'])}
    for i in range(7):
        seq=['V3','S1','S2','S3','S4','S5','SENSE3','GND']
        items['R'+str(222+i)]=('R141',seq[i:i+2])
    parts={ref:dict(part=c[like]['fields']['Trial part'],code=c[like]['fields']['China code'],
        value=c[like]['value'],pin_order=nets) for ref,(like,nets) in items.items()}
    # Input bias and output leakage are allowed in both directions.
    thresholds=[]
    for upper,lower,bias,v in product((594e3,606e3),(99e3,101e3),(-25e-9,25e-9),(.387,.404)):
        thresholds.append(v*(1+upper/lower)+bias*upper)
    assert min(thresholds)>2 and max(thresholds)<3.12
    vp_min=4.5
    cold_ref=vp_min*9900/(2525000+9900)
    ref_bias=1.2e-9*10100
    low_target=cold_ref-.005-ref_bias
    rejected=2*10100/(198000+10100)
    worst=.25*10100/(219780+10100)+1.2e-9*10100
    assert rejected>low_target>worst
    sink=3.4/64548+.17/219780
    # Cold ramp verification assumes fully discharged control capacitors.
    assert sink<.0004
    threshold_high=15.75*10100/(2475000+10100)+.005+ref_bias
    old_error=.005
    # Keep the original hold node. The release override is upstream of R141.
    pull=earliest=1e9
    slow=valid_off=0
    trials=[]
    for series,rest,bot,cap,leak,ib in product((64548,65852),(219780,224220),(9900,10100),
                                               (120e-9,240e-9),(-300e-9,300e-9),(-1.2e-9,1.2e-9)):
        scale=bot/(bot+series+rest)
        tau=cap*bot*(series+rest)/(bot+series+rest)
        def sample(u):
            return (u+series*leak)*scale + ib*bot*(1-scale)
        hi=sample(3.12-.4)
        low=sample(.1)
        assert hi>threshold_high and low<low_target
        pull=min(pull,hi-threshold_high)
        valid_off=max(valid_off,low)
        # Original fixed 0.4 V allowance at valid rails for the stop delay.
        tmin=tau*math.log(hi/threshold_high)
        tref=13.1*9900/(2525000+9900)-old_error-ref_bias
        tmax=tau*math.log((sample(3.4)-sample(.4))/(tref-sample(.4)))
        earliest=min(earliest,tmin)
        slow=max(slow,tmax)
        trials.append(tmin)
    assert earliest>0 and slow<.005
    sense_load=3.4/693000+25e-9
    v3load=3.4/(64548+219780)+300e-9
    assert v3load<20e-6
    delay=(4.5-1.8)/(3.66e-6/(440e-9*.50))
    assert delay>.00045
    assert c['R9']['pins']=={'1':'VP','2':'FAULTZ'}
    # A longer pull-up must still drive the high input through the FAULT divider.
    hi=((13.1-5e-6*202000)*9900/(1010000+9900+202000)-ref_bias)
    lo=.8*10100/(990000+10100)+ref_bias
    above=hi-threshold_high
    below=13.1*9900/(2525000+9900)-.005-ref_bias-lo
    assert min(above,below)>0
    # Independent worst bounds. Do not deduct any benefit for SD already low.
    fixed=json.loads((K.parents[1]/'revision-b-layout/carrier-feed/evidence/reserve.json').read_text())['fixed_stopped_uA']
    old=fixed+330+322+30
    r9_saving=15.75*(1/99000-1/198000)*1e6
    extra=13+1e6*sense_load
    total=old+extra+1e6*sink-r9_saving
    assert old+extra>3000 and total<3000
    # Charge load on the small local bypass during the fastest accepted VP ramp.
    cap_uA=120e-9*3.66e-6/(440e-9*.5)*1e6
    assert total+cap_uA<3000
    import csv
    from decimal import Decimal
    prices=ROOT.parent/'design-ratings/evidence/parts.csv'
    costs={r['mpn']:r['display_CNY'] for r in csv.DictReader(prices.read_text().splitlines())}
    parts_total=sum(Decimal(costs[x['part']]) for x in parts.values())
    return dict(old_uA=old,failed_uA=old+extra,new_uA=total,with_ramp_uA=total+cap_uA,
        high_fault_margin_mV=above*1000,low_fault_margin_mV=below*1000,extra_display_CNY=str(parts_total),proposed_parts=parts,replace_R141_1='CHECKED',replace_R9_1='FAULT_PULL',native_edit=False,hardware_verified=False,
        trial_count=len(trials),old_false_high_V=rejected,reference_after_errors_V=low_target,
        clamped_upper_V=worst,clamp_margin_mV=1000*(low_target-worst),sink_mA=1000*sink,
        V3_window_V=[min(thresholds),max(thresholds)],logic_high_margin_mV=pull*1000,
        logic_low_margin_mV=(low_target-valid_off)*1000,earliest_ms=earliest*1000,latest_ms=slow*1000,
        added_VP_uA=13,added_V3_uA=1e6*sense_load,max_command_uA=v3load*1e6,
        cold_ms=1000*delay,code=digest(Path(__file__)),release=False)

if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--save'],['--check'])
    results=run()
    print({k:v for k,v in results.items() if k!='proposed_parts'})
    dest=ROOT/'evidence/guard.json'
    if sys.argv[1]=='--save':dest.write_text(json.dumps(results,indent=1)+'\n')
    else:assert json.loads(dest.read_text())==results
