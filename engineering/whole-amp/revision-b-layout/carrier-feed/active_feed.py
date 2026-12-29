"""Trace charge, supply reserve and stopped leakage on the proposed T05-G input."""
from pathlib import Path
from hashlib import sha256
from itertools import product
from math import isclose
import sys,json,csv
import reserve
from reserve import read,HERE,R,E
L=HERE.parent
sys.path.insert(0,str(E.parent))
import power,records,fault_budget
FILES=[Path(__file__),Path(reserve.__file__),Path(power.__file__),Path(fault_budget.__file__),
       E/'fault.json',E/'results.json',E/'feed-two.csv',R/'evidence/aux-limits.json',
       L/'series-load/evidence/controls.json',HERE/'evidence/china.json',HERE/'evidence/bank.json',
       HERE/'evidence/reserve.json',*(records.LINKS[k]for k in ('mode','budget','basis','limits'))]
FIT='NXK 25V330 8*11.5'
DEVICE='LM73100RPWR'
IQ=.000612
SENSOR=1.e-7
BANK_A=4*82.5e-6
K=1000
VOLTS=(14.5,15.,15.4)
LOSSES=(0.,.030,.050,.125,.250,.9)


def validated():
    frozen=read(E/'fault.json')
    base=records.read('budget')['available_A']
    control=frozen['variants']['two']['power']
    assert not frozen['hardware_verified']and frozen['hold'] and not frozen['order']
    assert control['extra_mA']==fault_budget.delta('two')['extra_mA']
    items=read(HERE/'evidence/bank.json')['rows']+read(HERE/'evidence/china.json')['rows']
    inventory={x['model']:x for x in items}
    check={FIT:('C165678',4),DEVICE:('C3210761',1),'RC0603FR-07100RL':('C105588',1)}
    for key,(code,n) in check.items():
        item=inventory[key]
        assert item['record']['productCode']==code and item['total']>=n
    assert inventory[FIT]['record']['encapsulationModel']=='插件,D8xL11.5mm'
    assert read(HERE/'evidence/reserve.json')==reserve.ledger()
    return base,control


def runs():
    basis=records.rows('basis')
    table=records.read('mode')['tables']['BD']['published_by_V']
    with (E/'feed-two.csv').open()as f:prior=list(csv.DictReader(f))
    assert len(basis)==len(prior)==len(set(row['key']for row in basis))==576
    base,ctrl=validated()
    largest=0.
    # The spread covers a 12 V to 23 V part survey. A value at 15 V is an assumption.
    # Keep output and input currents distinct. Bank leakage replaces the saved charges.
    data=[]; repeats=0
    for j2,d,on in product(VOLTS,LOSSES,(False,True)):
        vp=j2-d
        control_A=IQ+j2/495000.+SENSOR
        raw=[]
        for a,b in zip(basis,prior,strict=True):
            assert a['key']==b['key']
            p=power.totals(a,j2,d,on,table)
            orig=p['RAW_A']+ctrl['extra_mA']/K
            if d in (0.,.9):
                diff=abs(float(b[power.label(j2,d,on)])-orig*K)
                largest=max(largest,diff)
                repeats+=1
            loss=control_A+BANK_A-float(a['bulk_A'])-50.e-6
            out=p['VP_current_A']+ctrl['extra_mA']/K+loss-control_A
            raw.append((orig+loss,a['key'],out))
        peak,case,amps=max(raw)
        extra=K*(peak-base)
        hard=extra+K*vp/5049-ctrl['V3_feed_mA']
        data.append(dict(j2_V=j2,total_drop_V=d,vp_V=vp,right_on=on,play_floor_met=vp>=14.25,
            case=case,J2_mA=peak*K,VP_mA=amps*K,new_control_mA=K*control_A,increment_mA=extra,
            V3_short_increment_mA=hard,margin_39_mA=39-hard,path_loss_mW=d*amps*K,
            extra_U6_W=extra*.001*(24.77068499754-14.5),cases=len(raw),
            over_39=sum(1 for a,_,_ in raw if (a-base)*K>39)))
    assert largest<1e-9 and repeats==6912
    selected=[q for q in data if not q['right_on'] and q['play_floor_met']]
    best=max(selected,key=lambda r:r['increment_mA'])
    worst=max(selected,key=lambda r:r['V3_short_increment_mA'])
    assert len(selected)==16 and worst['V3_short_increment_mA']<39
    return dict(repeated=repeats,max_error_mA=largest,points=len(data)*len(basis),base_mA=base*K,
                cases=data,peak_play=best,peak_limit=worst)


def rails():
    u6=read(R/'evidence/aux-limits.json')['rails']['U6']
    controls=read(L/'series-load/evidence/controls.json')['rows']
    rows=[r for r in controls if r['ma']==39 and r['usable']]
    assert len(rows)==1
    row=rows[0]
    low=u6['low_V']
    u=read(E/'results.json')
    t=records.read('limits')['power']
    a=u['VA']['total_mA']*.001
    scenarios=[]
    for kind,harness,loss in product(('normal','joint'),(0.,.25,.50,.75,1.0),(.03,.125,.25,.9)):
        path=row['wider'][kind]['drop_V']
        # Assume the harness after J1102 serves this driver only. Do not count the header again.
        amps=records.read('budget')['available_A']+.039
        raw=low-path-harness*amps
        vp=raw-loss
        va=raw-1.25-a*(2*503.99/3)
        scores=dict(J2=raw-14.5,raw_trip=raw-u['RAW']['rise_V'][1],bridge=vp-14.25,
                    VP_trip=vp-t['VP']['rise_V'][1],VA_trip=va-t['VA']['rise_V'][1])
        scenarios.append(dict(header=kind,after_J1102_ohm=harness,drop_V=loss,U6_V=low,
            J1102_V=low-path,J2_V=raw,VP_V=vp,VA_V=va,remaining_V=scores,
            allowed_after_header_ohm=(low-path-14.5)/amps,all_met=min(scores.values())>=0))
    return dict(rail=u6,points=scenarios,source_row=row['key'],source_index=61,
        passed=sum(x['all_met']for x in scenarios),cases=len(scenarios))


def startup():
    estimates=[]
    # Apply the manufacturer's dVdt estimate and a separate current-to-capacitance screen.
    # The VP bulk, IN3, bypass, plus added output pair are covered by the extra 10 uF.
    for capacitance,amp,frac,dvd in product((3,4),(1.15,2.,3.66),(.5,.80,1.,1.1),(100.,220.,440.)):
        c=capacitance*330*1.2+10
        rate=amp/(dvd*frac)
        im=c*rate
        ramp=15.75/rate
        estimates.append(dict(count=capacitance,nominal_dvdt_nF=dvd,retained=frac,source_uA=amp,
            max_uF=c,slew_V_ms=rate,ramp_ms=ramp,I_cap_mA=im,peak_linear_W=im*.01575,
            energy_to_charge_mJ=.0005*c*15.75**2))
    return estimates


def assemble():
    doc=reserve.ledger()
    fixed=doc['fixed_stopped_uA']
    residual=3000-fixed-BANK_A*1.e6
    # RCB is stated at +1 V. The numbers do not bound all output bias and temperature cases.
    assert 322<residual<400
    return dict(basis={str(p.relative_to(R.parent)):sha256(p.read_bytes()).hexdigest()for p in FILES},
        hardware_verified=False,operation_authorized=False,order=False,release=False,hold=True,
        steady=runs(),supply=rails(),startup=startup(),reverse_allowance_uA=residual,
        remaining_at_322_uA=residual-322,remaining_at_500_uA=residual-500)


if __name__=='__main__':
    assert __debug__
    out=assemble()
    f=HERE/'evidence/active-feed.json'
    if '--check'in sys.argv:assert read(f)==out
    else:f.write_text(json.dumps(out,indent=1,allow_nan=False,sort_keys=True)+'\n')
    print('active_feed.py',out['steady']['points'],out['steady']['peak_play'],out['steady']['peak_limit'])
    print('active_feed.py',out['supply']['passed'],out['supply']['cases'],out['remaining_at_322_uA'])
