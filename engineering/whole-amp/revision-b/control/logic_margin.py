"""Use both current and voltage when deciding the logic allowance. Recheck only limiting cases."""
import json
from math import isclose
from hashlib import sha256
from pathlib import Path
import sys

import logic_budget as b

SOURCE=b.E/'logic-budget.json'


def dc(row,service):
    # Regulator law in the original linear region. R215 sits at the local logic terminal.
    series=.05+row['series_ohm']
    logic=(row['source_V']-service*series)/(1.+series/row['preload_ohm'])
    branch=service+logic/row['preload_ohm']
    current=branch+row['ground_A']
    pin=row['source_V']-.05*branch
    regulator_in=11.4-(b.logic.HI+.25)*current
    assert regulator_in-pin>=2. and 0.<branch<1.5 and min(logic,pin)>2.5
    return dict(feed_A=current,pin_V=pin,local_V=logic,far_V=logic-service*.14*row['remote_load'],
             input_V=regulator_in)


def validate(data,card):
    budget=data['budget']
    threshold=budget['peak_feed_A']
    initial=json.loads(b.ARCHIVE.read_text())['steps']
    out={}
    for name,case in data['cases'].items():
        rows=case['rows']
        assert len(rows)==(128 if name=='previous' else 256)
        assert all(q['source']==initial[q['index']]['deck'] for q in rows)
        assert case['summary']==b.summary(rows)
        # The longer run separates the final value from charge still moving at 550 us.
        picks=[min(rows,key=lambda q:q['minimum_V']),max(rows,key=lambda q:q['maximum_V']),
               max(rows,key=lambda q:q['max_feed_A']),max(rows,key=lambda q:max(q['endpoint_error_A']))]
        comparisons=[]
        for p in {q['deck']:q for q in picks}.values():
            low,high=sorted(round(x,12) for x in (p['start_A'],p['end_A']))
            fine=b.run_case(card,initial[p['index']],high,low,p['preload_ohm'],p['ground_A'],step=.125,stop=.0025)
            a=dc(p,p['start_A'])
            z=dc(p,p['end_A'])
            exact=max(a['feed_A'],z['feed_A'])
            assert fine['source']==p['source'] and fine['deck']!=p['deck']
            comparisons.append(dict(index=p['index'],old=p['deck'],fine=fine,initial_dc=a,final_dc=z,
               delta_min_V=fine['minimum_V']-p['minimum_V'],delta_max_V=fine['maximum_V']-p['maximum_V'],
               endpoint_feed_error_A=abs(fine['endpoint_feed_A']-exact)))
        all_dc=[dc(q,v) for q in rows for v in (q['start_A'],q['end_A'])]
        stress=max(r['feed_A'] for r in all_dc)
        count=sum(x['max_feed_A']>threshold for x in rows)
        assert (stress>threshold)==(count>0)==(name in ('previous','overload'))
        out[name]=dict(exceeded=count,within_current_and_voltage=sum(
             r['meets_voltage'] and r['max_feed_A']<=threshold for r in rows),
             upper_dc_A=stress,margin_A=threshold-stress,minimum_dc_far_V=min(v['far_V'] for v in all_dc),
             replays=comparisons,max_endpoint_difference_A=max(q['endpoint_feed_error_A'] for q in comparisons),
             late_residual_A=max(max(q['fine']['endpoint_error_A']) for q in comparisons),
             peak_change_V=max(max(abs(q['delta_min_V']),abs(q['delta_max_V'])) for q in comparisons))
        print(name,len(rows),count,stress,out[name]['peak_change_V'],out[name]['max_endpoint_difference_A'],out[name]['late_residual_A'],flush=True)
    return out


def main(folder):
    data=json.loads(SOURCE.read_text())
    assert data['hashes'][Path(b.__file__).name]==sha256(Path(b.__file__).read_bytes()).hexdigest()
    status=validate(data,b.nd.card(folder))
    # DC model for a specified *measured* pin voltage. Omit the model's 0.05 ohm internal term.
    preload=data['budget']['preload']['resistance_min_ohm']
    service=b.SERVICE
    wire=.14
    series=.36
    terminal=4.75+service*wire
    needed=terminal+series*(service+terminal/preload)
    worst_pin=4.75
    far=(worst_pin-service*series)/(1+series/preload)-service*wire
    assert isclose((needed-service*series)/(1+series/preload)-service*wire,4.75)
    assert far<4.75<needed<4.90
    result=dict(hardware_verified=False,release=False,groups=status,wire_pair_ohm=wire,
        local_series_ohm=series,preload_minimum_ohm=preload,service_A=service,
        minimum_dc_pin_V=needed,at_4V75_pin_far_V=far,
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in [SOURCE,Path(b.__file__),Path(__file__)]},
        scope='DC model and selected longer time records. Keep transient and current limits separate. Screen the actual U5 pin at full load, temperature and line. A static pin requirement excludes transient, measurement and aging error. Keep the 159 mA load outside the allocation.')
    (b.E/'logic-margin.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':main(Path(sys.argv[1]))
