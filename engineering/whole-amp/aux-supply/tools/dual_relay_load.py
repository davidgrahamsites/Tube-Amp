"""Check two active relay regulators, then replay the selected CB-120 fault circuit."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from math import expm1
from pathlib import Path
from tempfile import TemporaryDirectory

from driver_reservoir_discharge import MODULE, port_detector, trial
from relay_base_clamp import measures

def steady(raw, feed, bleed, programmed, rsw, aux1, aux2):
    # Symmetric branches. Total downstream branch current = 2*branch.
    # For headroom, bound both branches at maximum demand. Headroom in the
    # observed branch decreases monotonically with current in the other one.
    branch=(programmed*bleed+raw-rsw*(aux1+2*aux2))/(bleed+feed+4*rsw)
    input_v=bleed*(branch-programmed)
    return dict(input_V=input_v,headroom_V=input_v-3.6-.3-1.3,
                first_A=aux1+aux2+2*branch,second_A=aux2+2*branch,
                feed_W=branch**2*feed,bleed_W=input_v**2/bleed)


def bounds(feed, tolerance=.01):
    low_current=1.2/(110*(1+tolerance))
    high_current=1.3/(110*(1-tolerance))+.000105
    low,high=1-tolerance,1+tolerance
    rows=[steady(raw,feed*f,1e4*b,current,rsw,*other)
          for raw,f,b,current,rsw,other in product((16.,26.92),(low,high),(low,high),
                  (low_current,high_current),(0,20),((0,0),(.004,.001)))]
    low_case=steady(16.,feed*high,10000*low,high_current,20,.004,.001)
    # Mix the highest possible pin voltage and current conservatively. Allow a
    # shorted LED, zero VCE and zero input feed drop from either common switch.
    max_in=max(r['input_V'] for r in rows)
    reg_W=(max_in-1.2)*high_current+.000105*1.3
    max_branch=(26.92+high_current*10000*low)/(10000*low+low*feed)
    branch_at_limit=high_current+10.2/(10000*low)
    return dict(feed_ohm=feed,resistance_tolerance=tolerance,both_on_low=low_case,
                minimum_LED_A=low_current-3.6/(6800*low),max_programmed_A=high_current,
                equal_switch_resistance_limit_ohm=(16-10.2-feed*high*branch_at_limit)/(4*branch_at_limit+.006),
                min_headroom_V=min(r['headroom_V'] for r in rows),
                max_normal_feed_W=(max_branch**2)*feed*high,
                max_normal_bleed_W=26.92**2/(10000*low),
                max_regulator_W=reg_W,test_board_Tj_at_70_C=70+reg_W*51.5,
                max_first_switch_W=20*(2*max_branch+.005)**2,
                max_second_switch_W=20*(2*max_branch+.001)**2,
                hard_input_short_feed_W=26.92**2/(feed*low))


def one_input_short():
    # The remaining channel stays fully commanded. 20 ohm is an engineering
    # sensitivity at temperature; individual series switches need not match.
    feed=330*.98
    bleed=10000*.98
    current=1.3/(110*.98)+.000105
    intercept=current*bleed/(feed+bleed)
    slope=1/feed+1/(feed+bleed)
    cases=[]
    for first,second in product((0,20), repeat=2):
        bus=(26.92-first*.004-(first+second)*(.001+intercept))/(1+(first+second)*slope)
        i2=.001+intercept+slope*bus
        i1=.004+i2
        cases.append(dict(first_ohm=first,second_ohm=second,bus_V=bus,first_A=i1,second_A=i2,
                          first_W=first*i1**2,second_W=second*i2**2,
                          shorted_branch_feed_W=bus**2/feed))
    return cases


def regulator_control(library, feed, raw, pair, *, bus_bleed=0):
    # Fix terminal drops to exercise V_F mismatch without assuming a vendor LED I-V curve.
    deck=f"""Two LM317L sources, both contacts commanded on
.lib "{library}"
Vraw raw 0 {raw}
Rfirst raw mid 20
Rsecond mid bus 20
Ifirst mid 0 4m
Isecond bus 0 1m
"""
    if bus_bleed:
        deck += f"Rbus bus 0 {bus_bleed}\n"
    tests={}
    for n,v in enumerate(pair,1):
        # Blocking diode with the requested V_F at 11 mA, including 5 ohm slope resistance.
        sat=.011/expm1((v-.011*5)/(3*.0258649))
        deck+=f"""
Rf{n} bus pin{n} {feed*1.01}
Rb{n} pin{n} 0 9900
C{n} pin{n} 0 100n
Xr{n} pin{n} adj{n} out{n} LM317L_TRANS
Rset{n} out{n} adj{n} 108.9
Rsh{n} adj{n} cath{n} 6732
Dled{n} adj{n} probe{n} led{n}
.model led{n} D(Is={sat} N=3 Rs=5)
Vled{n} probe{n} cath{n} 0
Vce{n} cath{n} 0 .3
"""
        tests[f'led{n}']=f'AVG I(Vled{n}) FROM=100u TO=180u'
        tests[f'head{n}']=f'AVG V(pin{n},out{n}) FROM=100u TO=180u'
    deck+='.tran 0 200u 0 1u\n'
    for name,test in tests.items():
        deck+=f'.meas tran {name} {test}\n'
    values=measures(deck,tests)
    if not all(.010<values[f'led{n}']<.0125 and 0<values[f'head{n}']<raw for n in (1,2)):
        raise ValueError(f'Invalid LM317L operating point: {values}')
    return dict(feed_ohm=feed,raw_V=raw,LED_V_at_11mA=pair,
                **({"bus_bleed_ohm": bus_bleed} if bus_bleed else {}),**values)


def run(ti_detector,ti_regulator):
    assert sha256(ti_regulator.read_bytes()).hexdigest()=='52c881eccf05988114f34e1a78033215476cc24d3a5836df7640bd21a96d99f3'
    previous=json.loads((MODULE/'results/driver-reservoir-discharge.json').read_text())['rows']
    with TemporaryDirectory() as directory:
        model=port_detector(ti_detector,Path(directory))
        jobs=[(model,r['raw_V'],r['temperature_C'],'passive',r['event'],r['fault'])
              for r in previous if r['discharge']=='passive']
        both_jobs=product([model],(16.,26.92),(25,70),['passive'],
                          ('on before loss','clear on','fresh command','startup','both cold'),[None])
        with ThreadPoolExecutor(max_workers=3) as pool:
            rows=list(pool.map(lambda j:trial(j,feed_ohm=330),jobs))
            both=list(pool.map(lambda j:trial(j,feed_ohm=330,both_commands=True),both_jobs))
            controls=list(pool.map(lambda j:regulator_control(ti_regulator,*j),
                         product((390,330),(16.,26.92),((3.6,3.6),(2.0,3.6)))))
    if any('unresolved' in r for r in rows+both):
        raise RuntimeError('Missing LTspice measurements')
    return dict(bounds=[bounds(f,t) for f,t in product((390,360,330),(.01,.02))],dc_controls=controls,
                one_input_short=one_input_short(),two_commands=both,rows=rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('detector',type=Path)
    parser.add_argument('regulator',type=Path)
    args=parser.parse_args()
    result=run(args.detector.resolve(),args.regulator.resolve())
    (MODULE/'results/dual-relay-load.json').write_text(json.dumps(result,indent=1)+'\n')
