"""Bound the retained B receiver and assign its standing current inside the pickup allowance."""
from math import log
from itertools import product
from pathlib import Path
from hashlib import sha256
import json

import u4_command_bounds as direct
E=direct.E
ERR=.02
DRIVE=1e3
RETURN=27.4e3
PILOT=43.2e3
PULL=10e3
REF=100e3
VLOW=3.135
VHIGH=3.465
SENSOR_ERROR=.050
INPUT_A=1e-6
LOAD_A=11e-6
OFF_A=10e-6
UPPER_US=25.
OVERDRIVE=.10
HIGH=2.4
LOW=.4
WIRE_CAP=500.e-12
PIN_CAP=100.e-12
CABLE=2.
OUT_LIMIT=.8
OTHER_3V3=5.
LEADS={
    'TLV7041DBVR':(1,737198),
    'SN74LVC2G17DBVR':(1,10972),
    'SN74LVC1G74DCUT':(1,83766),
    'RT0603BRD07100KL':(2,123807),
    'RT0603BRD0710KL':(2,96405),  # Separate CLEAR pull-up and ARM pull-down.
    'RT0603BRD071KL':(1,112001),
    'RC0603FR-0727K4L':(2,177136),
    'CC0805KRX7R9BB104':(3,50686),
}


def china():
    out={k:dict(pieces=n,url=f'https://item.szlcsc.com/{p}.html',order=0,stage='receiver')
         for k,(n,p) in LEADS.items()}
    for k,v in direct.sources().items():
        if k in out:
            assert out[k]['url']==v['url']
            out[k]['pieces']+=v['trial_pieces']
            out[k]['stage']='pilot and receiver'
        else:
            out[k]=dict(pieces=v['trial_pieces'],url=v['url'],order=0,stage='pilot')
    assert sum(x['pieces'] for x in out.values())==20
    return out


def reference():
    rows=[]
    for rail,up,down,iu,off in product((VLOW,VHIGH),(-ERR,ERR),(-ERR,ERR),(-INPUT_A,INPUT_A),(-SENSOR_ERROR,SENSOR_ERROR)):
        g1=1/(REF*(1+up))
        g2=1/(REF*(1+down))
        trip=(rail*g1+iu)/(g1+g2)+off
        rows.append(dict(V=rail,up=up,down=down,leak_A=iu,error_V=off,threshold_V=trip))
    lo=min(q['threshold_V'] for q in rows)
    hi=max(q['threshold_V'] for q in rows)
    low=direct.high(2,1,27,-ERR,ERR,-ERR)['drive_low']
    high=direct.high(2,1,27,-ERR,ERR,-ERR)['released_min_V']
    assert len(rows)==32 and low+OVERDRIVE<lo<hi<high-OVERDRIVE
    return dict(corners=rows,min_V=lo,max_V=hi,falling_margin_V=lo-low,rising_margin_V=high-hi)


def falling(t0,final,limit,rc):
    if final>=limit:return None
    return rc*log((t0-final)/(limit-final))*1.e6


def switch():
    out=[]
    for n,a,b in product((1,2),(-ERR,ERR),(-ERR,ERR)):
        shunt=RETURN*(1+a)/n
        source=DRIVE*(1+b)
        high=(HIGH/source-LOAD_A)/(1/source+1/shunt)
        low=(LOW/source+LOAD_A)/(1/source+1/shunt)
        off=(OFF_A+LOAD_A)*shunt
        broken=LOAD_A*shunt
        fault=VHIGH/source+LOAD_A
        fall=falling(VHIGH+source*LOAD_A,low,OUT_LIMIT,PIN_CAP/(1/shunt+1/source))
        off_t=falling(VHIGH+source*LOAD_A,off,OUT_LIMIT,PIN_CAP*shunt)
        assert high>=2 and low<OUT_LIMIT and off<OUT_LIMIT and broken<OUT_LIMIT
        assert fault<.016 and 0<fall<off_t
        out.append(dict(returns=n,src_ohm=source,pd_ohm=shunt,min_high_V=high,max_low_V=low,
                high_impedance_V=off,broken_V=broken,fall_us=fall,fully_off_us=off_t,
                max_short_A=fault,drive_W=VHIGH**2/source))
    return out


def timing(ref,shdn):
    r=PILOT*(1+ERR)
    # Only the comparator sees this wire. SHDN no longer feeds it.
    final=r*INPUT_A
    crossing=falling(2.55,final,ref['min_V']-OVERDRIVE,r*WIRE_CAP)
    pin=max(q['fall_us'] for q in shdn)
    # Allocate 1 us for a driven low at CLEAR, both logic changes and the Q transition.
    total=crossing+UPPER_US+1.+pin+1.5
    # One open return and larger cable capacitance. Keep a failed case for comparison.
    wide=2*crossing+UPPER_US+1.+pin+1.5
    limit=(60.-UPPER_US-1.-pin-1.5)*WIRE_CAP/crossing
    pull=PULL*(1+ERR)
    v_clr=VLOW-pull*7.e-6
    unbuffered=pull*50.e-12*log((v_clr-.8)/(v_clr-2.))/1.2*1.e9
    t_release=pull*50.e-12*log(v_clr/(v_clr-2.3))*1.e6
    assert unbuffered>10. and v_clr>2.3 and pull*7.e-6<.65 and t_release<1.
    assert total<60. and wide>total and limit>WIRE_CAP
    return dict(pilot_open_V=final,pilot_to_overdrive_us=crossing,pin_us=pin,trial_comparator_us=UPPER_US,
        logic_us=1.,switch_us=1.5,fall_us=total,double_cap_us=wide,max_cap_pF=limit*1.e12,
        double_cap_under_60=wide<60.,clear_release_min_V=v_clr,arm_open_max_V=pull*7.e-6,
        direct_clock_ns_per_V=unbuffered,raw_clear_to_buffer_us=t_release,
        assumed_schmitt_V=[.65,2.3],max_allowed_buffer_output_ns_per_V=10,
        limits='Impose 100 mV final overdrive. The 25 us comparator plus 1 us logic allocations require proof at both rail edges. Use 50 pF maximum at CLEAR. Enforce the flip-flop input slope at its pins. Do not count an unpowered, floating or drifting supply as a driven low.')


def budget():
    m,=[q for q in json.loads(direct.RANGE.read_text())['budget']['rows'] if q['mode']=='mixed']
    current=m['sum_mA']
    other=m['parts_mA']['other_allowance']
    assert current==31.15 and other==OTHER_3V3
    # Simultaneous opposite states and full logic swings deliberately overcount standing load.
    use=dict(midpoint=1e3*VHIGH/(2*REF*(1-ERR)),clear=1e3*VHIGH/(PULL*(1-ERR)),
             arm=1e3*VHIGH/(PULL*(1-ERR)),drive=1e3*(2*VHIGH/(RETURN*(1-ERR))+LOAD_A),
             compar_buffer_latch=.050,inputs_outputs=.050)
    reserve=1.25
    assert sum(use.values())<reserve<other
    # Treat the raw tap as at most 100 mV above the converter input for this paired estimate.
    # Each current curve is convex in the rail. Its maximum is at one of the interval ends.
    rows=[]
    for v,n,rail,eff in product((16.,27.),(3,2),(3.3,VHIGH),(.75,.80)):
        added=(v+.1)*1.e3/(n*direct.UP*(1-ERR))
        base=current*rail/(v*eff)+.4
        val=base+added
        rows.append(dict(raw_V=v,upper=n,rail_V=rail,efficiency=eff,command_mA=added,monitor_mA=base,
            total_mA=val,remaining_mA=10-val,pass_dc=val<=10,
            required_efficiency=current*rail/(v*(10-.4-added))))
    assert all(q['pass_dc'] for q in rows if q['upper']==3 or q['efficiency']==.8)
    assert sum(not q['pass_dc'] for q in rows)==1
    return dict(receiver_mA=use,sum_mA=sum(use.values()),reserved_mA=reserve,other_left_mA=other-reserve,
        source_rows=rows,peak_min_efficiency=max(q['required_efficiency'] for q in rows),
        condition='Same rail for the converter and pilot. Use a 0.10 V maximum differential and extend the differential allowance past 27 V for the current bound only. Keep the full mixed 31.15 mA even after assigning the receiver. This is a static allocation. It excludes capacitive charging, transitions, ground displacement and a welded or shorted output.')


def run():
    ref=reference()
    shdn=switch()
    t=timing(ref,shdn)
    power=budget()
    sources=[Path(__file__),Path(direct.__file__),direct.RANGE]
    result=dict(release=False,hardware_verified=False,reference=ref,switch=shdn,timing=t,power=power,
                parts=china(),hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in sources})
    (E/'receiver-window.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print(ref['min_V'],ref['max_V'],min(q['min_high_V'] for q in shdn),max(q['max_low_V'] for q in shdn),
        max(q['high_impedance_V'] for q in shdn),max(q['fully_off_us'] for q in shdn),t)
    print(power['sum_mA'],power['peak_min_efficiency'],[q for q in power['source_rows'] if not q['pass_dc']])


if __name__=='__main__':run()
