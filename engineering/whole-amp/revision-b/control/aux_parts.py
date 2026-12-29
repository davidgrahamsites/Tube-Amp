"""Compare two China catalog leads with the installed R803 and R804 interval."""
from hashlib import sha256
import json
from pathlib import Path
import csv

E=Path(__file__).resolve().parents[1]/'evidence'
A=E/'jack-budget.json'
P=E/'one-parts.csv'
LEADS=[('SQF10 8R2 J B 187 10A N','C3039461',600,'https://item.szlcsc.com/3593265.html',
        'Tyohm. The catalog shows 12.5 mm lead pitch. Check body, support, pulse and temperature.'),
       ('175-8R2-JTW','C17394008',50,'https://item.szlcsc.com/18523185.html',
        'RCD. The catalog shows 43.7 by 8.9 mm. Ask the factory about the actual 5% grade and pulse.')]
SPEC='https://www.rcdcomponents.com/wp-content/uploads/2022/01/100-Series-Datasheet_RevI.pdf'


def trial(ppm,selection):
    delta=130*ppm/1.e6
    a,b=selection['installed_U5_ohm']
    room=(8.10,8.30)
    low=2*(room[0]*.95-.05)*(1-delta)
    high=2*(room[1]*1.05+.05)*(1+delta)
    lower=(a/2/(1-delta)+.05)/.95
    upper=(b/2/(1+delta)-.05)/1.05
    i=selection['peak_U5_A']
    volts=11.4-i*(high+selection['extra_series_ohm'])
    return dict(ppm_per_K=ppm,delta_K=130.,room_ohm=room,low_pair_ohm=low,high_pair_ohm=high,
        inherits=low+1.e-10>=a and high<=b+1.e-10,maximum_room_interval_ohm=[lower,upper],
        room_feasible=lower<=upper,least_input_V=volts,max_individual_W=high*.5*i*i)


def run():
    j=json.loads(A.read_text())['selection']
    with P.open() as f:
        parts={r['mpn']:r for r in csv.DictReader(f)}
    main=parts['SQP10AJB-8R2']
    assert main['fit']=='2' and all(r[0] not in parts for r in LEADS)
    base=trial(300,j)
    assert base['inherits'] and abs(base['least_input_V']-j['minimum_U5_V'])<1.e-10
    variants=[dict(mpn=part,code=code,url=url,notes=notes,model=trial(tcr,j),approved=0)
              for part,code,tcr,url,notes in LEADS]
    assert not variants[0]['model']['room_feasible'] and variants[1]['model']['inherits']
    out=dict(release=False,hardware_verified=False,orders=0,original=main['mpn'],base=base,candidates=variants,
          hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in (P,A,Path(__file__))},spec=SPEC,
          note='Keep the same 5 percent plus 0.05 ohm change and temperature swing for comparison. A catalog temperature coefficient alone does not establish this bound. The RCD general data ask for factory confirmation at tolerance above 1 percent. Keep both parts outside the kit.')
    (E/'aux-parts.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    print([(v['mpn'],v['model']) for v in variants])


if __name__=='__main__':run()
