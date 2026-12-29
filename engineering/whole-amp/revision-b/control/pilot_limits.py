"""Choose a pilot source and opening delay. Keep comparator loading separate from the real SHDN pin."""
from itertools import product
from math import log
from pathlib import Path
from hashlib import sha256
import json
import receiver_window as w

E=w.E
SOURCE=10e3
SENSE=68e3
COUNT=4
VSTART=2.55
STOP=60.


def candidates(n,r):
    d=w.direct
    err=w.ERR
    # Use independent extrema for current, drop and opening time.
    ref=w.reference()
    at_low=d.FIRST-d.FILTER*(1+err)*d.IQ
    forward=n*SOURCE*(1+err)+d.FILTER*(1+err)+w.CABLE
    avail=(at_low-VSTART)/forward-VSTART*2/(r*(1-err))-d.LEAK-w.INPUT_A
    sink=d.LAST/((n-1)*SOURCE*(1-err))+w.INPUT_A
    trial=w.timing(ref,w.switch())
    fixed=trial['fall_us']-trial['pilot_to_overdrive_us']
    remain=r*(1+err)
    final=remain*w.INPUT_A
    t=w.falling(VSTART,final,ref['min_V']-w.OVERDRIVE,remain*w.WIRE_CAP)
    allowable=(STOP-fixed)*w.WIRE_CAP/t
    bad=27*(r/2)/(d.FILTER+n*SOURCE+r/2)
    paired=power(n)
    return dict(count=n,each_ohm=SOURCE,return_each_ohm=r,fall_us=t+fixed,pilot_us=t,
        pin_and_logic_us=fixed,fall_1000p_us=2*t+fixed,ceiling_pF=allowable*1.e12,open_V=final,
        source_floor_A=avail,short_sink_A=sink,unclamped_V=bad,
        max_current_mA=max(x['total_mA'] for x in paired),
        min_efficiency=max(x['minimum_efficiency'] for x in paired),
        accepted_at_500pF=t+fixed<STOP and avail>=.0002 and sink<=.0027 and
          max(x['total_mA'] for x in paired)<=10.)


def power(n):
    d=w.budget()
    out=[]
    for q in d['source_rows']:
        num=n if q['upper']==3 else n-1
        high=q['raw_V']+.1
        current=high*1.e3/(num*SOURCE*(1-w.ERR))
        out.append(dict(remaining=num,short=num!=n,raw_V=q['raw_V'],V=q['rail_V'],eta=q['efficiency'],
            converter_mA=q['monitor_mA'],add_mA=current,total_mA=q['monitor_mA']+current,
            minimum_efficiency=q['rail_V']*31.15/(q['raw_V']*(10-.4-current))))
    return out


def limits():
    rows=[]
    d=w.direct
    for n,m,v,x,y,z in product((COUNT,COUNT-1),(2,1),(15.9,27.),*([(-w.ERR,w.ERR)]*3)):
        rs=n*SOURCE*(1+x)
        sh=SENSE*(1+y)/m
        f=d.FILTER*(1+z)
        avail=(v-f*d.IQ-VSTART)/(rs+f+w.CABLE)-VSTART/sh-w.INPUT_A-d.LEAK
        sink=v/rs+w.INPUT_A
        off=.35+w.CABLE*w.INPUT_A
        on=2.45-w.CABLE*sink
        vdd=v-f*(d.IQ+sink)
        assert avail>=200.e-6 and sink<.0027 and off<1.33 and on>1.97 and vdd>=2.7
        rows.append(dict(upper=n,returns=m,source_V=v,tol=[x,y,z],available_A=avail,B_supply_floor_V=vdd,
            max_sink_A=sink,low_V=off,high_V=on,one_resistor_W=sink**2*SOURCE*(1+x)))
    return rows


def catalogue():
    parts=w.china()
    old=parts.pop('RT0603BRD0743K2L')
    assert old['pieces']==2 and parts['RT0603BRD0710KL']['pieces']==5
    parts['RC0603FR-0768KL']=dict(pieces=2,url='https://item.szlcsc.com/115877.html',order=0,stage='pilot')
    parts['RT0603BRD0710KL']['pieces']+=1
    assert sum(q['pieces'] for q in parts.values())==21
    return parts


def run():
    values=[candidates(n,r) for n,r in product((3,4,5),(43200.,62000.,68000.,100000.))]
    chosen,=[q for q in values if q['count']==COUNT and q['return_each_ohm']==SENSE]
    assert chosen['accepted_at_500pF'] and chosen['fall_1000p_us']>60.
    assert not values[0]['accepted_at_500pF']
    rows=limits()
    assert len(rows)==64
    # At 27 V, 4.7 kOhm with 2 percent low spread and only 80 nF.
    min_cap=27/(.10e6*4700*.98)
    dvdt=27/(4700*.98*80.e-9)*1.e-6
    assert dvdt<=.10
    code=[Path(__file__),Path(w.__file__),Path(w.direct.__file__),w.direct.RANGE,E/'receiver-window.json']
    result=dict(release=False,hardware_verified=False,selection=chosen,options=values,power=power(COUNT),
        rows=rows,parts=catalogue(),hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in code},
        vdd_B=dict(required_min_nF=min_cap*1.e9,at_80nF_V_per_us=dvdt,fault_W=27**2/(4700*.98)),
        assumptions='Use 15.9 to 27 V at the detector, 2% total spread, 1 uA pilot input, 300 nA reset leakage, 20 uA supply and 2 ohms in the link. Split 200 uA or more between two shunts for screening. A clamp can take most of the current. Confirm accuracy independently. Use a paired 16 to 27 V converter and no more than 0.1 V positive tap difference for the input budget. Test at 75 and 80 percent efficiency. Count no device timing, inrush, fault energy or isolation proof.')
    (E/'pilot-limits.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
    print(chosen,min(q['B_supply_floor_V'] for q in rows),max(q['one_resistor_W'] for q in rows))
    print([q for q in values if q['accepted_at_500pF'] and q!=chosen],result['vdd_B'])


if __name__=='__main__':run()
