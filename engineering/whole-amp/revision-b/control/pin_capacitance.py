"""Read a saved public Samsung product page once. Keep the derived screen and a few numerical checks."""
from pathlib import Path
from hashlib import sha256
import sys
import json

REV=Path(__file__).resolve().parents[1]
URL='https://product.samsungsem.com/mlcc/CL32B106KBJNNN.do'
DATA='https://www.analog.com/media/en/technical-documentation/data-sheets/lt3086.pdf'


def point(points,volts):
    # Bound a region by the lowest typical value at a sample through the NEXT tabulated voltage.
    # The table can arrive out of order. Do not assume a slope between samples.
    above=min(x for x,y in points if x>=volts)
    x,y=min((v for v in points if v[0]<=above),key=lambda q:q[1])
    assert x==above
    return dict(max_voltage=volts,example_voltage=x,change_percent=y)


def evaluate(one):
    # These factors are a sensitivity assumption. The manufacturer's curves are typical.
    factor=1+one['change_percent']/100
    rows=[]
    for count in (1,2,3):
        typical=count*10*factor
        tol=typical*.9
        warm=tol*.85
        aging=warm*.90
        rows.append(dict(count=count,typical_uF=typical,initial_low_uF=tol,with_temp_uF=warm,
                       with_extra_loss_uF=aging,screen=aging>=10))
    assert rows[-1]['screen'] and not rows[-2]['screen']
    return dict(**one,sensitivity=rows)


def run(file):
    data=json.JSONDecoder().raw_decode(file.read_text().split('var datasheetData = ')[1])[0]
    row,=[r for r in data if r['graphType']=='DCBias']
    s,=row['selectPartsList']
    assert (s['partsName'],s['degC'],s['dsDcFre'],s['dsDcSign'])==('CL32B106KBJNNN',25.,1000,1.)
    plot,=s['chartList']
    assert plot['asixYOption']=='DeltaC'
    points=sorted((float(z['x']),float(z['y']))for z in plot['data'])
    results=[evaluate(point(points,v)) for v in (12.6,13.2,15.75)]
    # Check the charge interval at the U4 pin. Keep C203 under 200 nF total.
    upper=3*10*1.10*1.15*(1+max(y for _,y in points)/100)
    low=results[1]['sensitivity'][-1]['with_extra_loss_uF']
    c204=(80.,110.)
    bounds=[low+c204[0],upper+c204[1]+.2]
    assert bounds[0]>=90 and bounds[1]<=150
    result=dict(hardware_verified=False,source=URL,source_page_sha256=sha256(file.read_bytes()).hexdigest(),
       part='CL32B106KBJNNNE',family=s['partsName'],requirement=DATA,required_effective_uF=10,
       scope='Typical DC bias at 25 C and 1 kHz with 1 V AC. Next higher tabulated bias point. Compare independent -10 percent initial, -15 percent thermal and a further -10 percent loss. No joint tolerance guarantee. Check ESR and capacitance under load, temperature and aging.',
       data_points=len(points),results=results,unbiased_upper_percent=max(y for _,y in points),
       C204_operating_screen_uF=c204,U4_output_uF=bounds,U4_trial_uF=[90,150])
    print(results[0]['sensitivity'][1],bounds)
    (REV/'evidence/pin-capacitance.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
