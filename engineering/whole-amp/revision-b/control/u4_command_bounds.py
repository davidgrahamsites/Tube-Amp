"""Bound the default-off command at the first TPS26630. Keep A and B independent."""
from hashlib import sha256
from itertools import product
from math import log
from pathlib import Path
import csv
import json

E=Path(__file__).resolve().parents[1]/'evidence'
RANGE=E/'monitor-range.json'
KIT=E/'one-parts.csv'
PARTS={'RT0603BRD0710KL':3,'RT0603BRD0743K2L':2,'LM4040A25IDBZR':2}
FIRST=15.9
LAST=27.
UP=10e3
PD=43.2e3
FILTER=4.7e3
TOTAL_ERROR=.02
HIGH_PIN=2.55
LOW_PIN=2.45
LOGIC_OFF=.8
LOGIC_ON=2.
IQ=20e-6
LINE=1.e-6
LEAK=.3e-6
INTERNAL=10e-6
CAP=500.e-12
WIRE_OHM=2.
LIMIT=.0027


def high(n,m,volts,a,b,c,fault='none'):
    # At least two series resistors remain. A broken or shorted clamp is tested separately.
    rf=FILTER*(1+c)
    source=volts-rf*IQ
    rd=PD*(1+b)/m
    ru=n*UP*(1+a)
    # Try the highest clamp voltage and count the full current envelope in the adverse direction.
    available=(source-HIGH_PIN)/(ru+rf+WIRE_OHM)-HIGH_PIN/rd-LINE-LEAK-INTERNAL
    sink=LAST/ru+LINE+INTERNAL
    lowlimit=.35+WIRE_OHM*(LINE+INTERNAL)
    voltage_min=LOW_PIN-WIRE_OHM*sink
    prev=(source-HIGH_PIN)/(ru+rf+WIRE_OHM)
    return dict(n=n,m=m,fault=fault,V=volts,tolerance=[a,b,c],min_clamp_sum_A=available,
        drive_low=lowlimit,released_min_V=voltage_min,max_sink_A=sink,source_high_test_A=prev,
        steady_U1_W=sink*sink*UP*(1+a),steady_ref_W=sink*HIGH_PIN,
        static_screen=available>=.0002 and sink<LIMIT and voltage_min>LOGIC_ON and lowlimit<LOGIC_OFF)


def open_lead(count,cap,extra=LINE):
    # Count the eFuse internal pullup separately. Keep the end resistors local to the pin.
    bottom=PD*(1+TOTAL_ERROR)/count
    residual=bottom*(INTERNAL+extra)
    t=None if residual>=LOGIC_OFF else bottom*cap*log((HIGH_PIN-residual)/(LOGIC_OFF-residual))
    return dict(remaining=count,extra_leak_A=extra,load_pF=cap*1.e12,final_V=residual,
          falling_us=None if t is None else 1.e6*t,
          plus_switch_us=None if t is None else 1.e6*t+1.5)


def sources():
    entries=list(csv.DictReader(KIT.open(encoding='utf-8-sig')))
    acc={row['mpn']:dict(trial_pieces=PARTS[row['mpn']],url=row['china_catalog'],approved=0)
         for row in entries if row['mpn'] in PARTS}
    assert acc.keys()==PARTS.keys() and all(o['url'].startswith('https://item.szlcsc.com/') for o in acc.values())
    return acc


def power():
    d=json.loads(RANGE.read_text())['budget']
    m,=[x for x in d['rows'] if x['mode']=='mixed']
    assert m['sum_mA']==31.15 and d['current_budget_mA']==10
    # Use the 16 V floor, not an earlier nominal rail minimum. Combine adverse separate voltages.
    base=m['sum_mA']*3.3/(.75*16)+.4
    # Assign up to the full command-leg short-to-ground current with its three resistors intact.
    add=1000*LAST/(3*UP*(1-TOTAL_ERROR))
    short=1000*LAST/(2*UP*(1-TOTAL_ERROR))
    assert base+add<10<base+short
    return dict(mixed_mA=base,new_upper_mA=add,remaining_mA=10-base-add,
        upper_one_short_mA=short,upper_one_short_total_mA=base+short,
        worst_supply_filter_short_to_ground_W=LAST**2/(FILTER*(1-TOTAL_ERROR)),
        efficiency_required=3.3*m['sum_mA']/((10-.4-add)*16))


def main():
    tol=(-TOTAL_ERROR,TOTAL_ERROR)
    checks=[]
    for n,m,tag in [(3,2,'normal'),(2,2,'one series short'),(3,1,'one return open'),(2,1,'both changes')]:
        for v,a,b,c in product((FIRST,LAST),tol,tol,tol):
            checks.append(high(n,m,v,a,b,c,tag))
    assert len(checks)==64 and all(r['static_screen'] for r in checks)
    paths=[open_lead(n,p*1.e-12) for n,p in product((2,1),(100,500,1000))]
    weak=open_lead(1,CAP,10.e-6)
    assert weak['falling_us'] is None and all(q['final_V']<LOGIC_OFF for q in paths)
    x=next(q for q in paths if q['remaining']==1 and round(q['load_pF'])==500)
    assert x['plus_switch_us']<60
    # Absent local pulldowns, the eFuse pin tends high. Two shunts missing can raise the pin above 5 V.
    no_clamp=LAST*(PD/2)/(FILTER+3*UP+PD/2)
    assert no_clamp>5.5
    # Unpowered or shorted source-side RESET rail. Only credit the pull-down circuit below VPOR.
    por=1.4
    top=3*UP*(1-TOTAL_ERROR)
    bot=PD*(1+TOTAL_ERROR)/2
    high_z=(por/top+INTERNAL+LINE)/(1/top+1/bot)
    result=dict(hardware_verified=False,release=False,records=checks,opens=paths,
         adverse_leakage=weak,unclamped_V=no_clamp,added_control=power(),at_POR_V=high_z,
         minimum_pair_A=min(q['min_clamp_sum_A'] for q in checks),
         max_control_sink_A=max(q['max_sink_A'] for q in checks),
         dead_lead_bound_us=x['plus_switch_us'],pre_trigger_open_ok=high_z<LOGIC_ON,
         allowed_extra_A_at_800mV=LOGIC_OFF/(PD*(1+TOTAL_ERROR))-INTERNAL,
         trial_catalog=sources(),
         hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),RANGE]},
         assumptions='Trial only. Static supply 15.9 to 27 V at the B feed. Combined installed resistance spread 2 percent. Assume 20 uA other load on VDD B, a 2 ohm command lead and 1 uA extra leakage. Bracket the SHDN pin by 10 uA in each direction. Use 2.45 to 2.55 V as a trial clamp window. Two independent shunts need a combined 200 uA screening floor. Sharing, temperature, leakage and actual dynamic behavior remain open.',
         exclusions='A clamp short, a broken upper chain or a shorted return must block startup. One clamp open leaves a single clamp. Both clamps open can violate the absolute pin limit. A wire short to a source, a lost local return, a broken RESET pin solder joint or a welded permission contact can defeat the path. Require a separate command latch and fresh authorization after any loss. The current reserve covers the added intact chain only. No capacitor inrush or fault energy credit.')
    (E/'u4-command-bounds.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
    print(result['minimum_pair_A'],result['max_control_sink_A'],x['plus_switch_us'],high_z,weak,no_clamp,result['added_control'])


if __name__=='__main__':main()
