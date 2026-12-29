"""Check complete 5 V series paths in the archived doubler load model.

Series resistance includes leads, switch, contacts, fusing and the fixed element.
The winding itself is already in the simulation. Keep the converter warm.
"""
from pathlib import Path
from hashlib import sha256
import json
import sys
from itertools import product

REV=Path(__file__).resolve().parents[1]
TOOLS=REV.parent/'tools'
sys.path.insert(0,str(TOOLS))
from check_heater_charge_pulses import pulses

PROFILES=[(20,.8,1.2,.003,'125C'),(80,1.2,.8,.045,'cold'),
          (20,.8,1.2,.012,'25C'),(80,.8,1.2,.003,'125C')]
LOADS=[(220,.9,False),(220,.9,True),(120,.9,True),(120,1.1,False)]


def simulate(milliohms):
    results=[]
    for (n,line,over),(cu,dcr,cap,esr,temp) in product(LOADS,PROFILES):
        r=pulses((n,line,over,temp,esr,cu,dcr,cap,milliohms/1000))
        r['within']=r['converter_raw_min_V']>=9 and r['converter_raw_max_V']<=36 and r['winding_rms_A']<=4 and max(r['cap_ripple_Arms'])<=r['cap_ripple_limit_A'] and max(r['cap_max_V'])<=16
        results.append(r)
    return results


def summarize(series,rows):
    assert len(rows)==16
    return dict(milliohms=series,within=sum(x['within'] for x in rows),
        minimum_V=min(x['converter_raw_min_V'] for x in rows),
        maximum_A=max(x['winding_rms_A'] for x in rows),
        maximum_peak_A=max(x['winding_pk_A'] for x in rows),
        maximum_loss_W=max(x['series_loss_W'] for x in rows),
        maximum_delta_V=max(x['prior_trough_delta_V'] for x in rows))


def main(tmp,args):
    cache=tmp/'heater-path'
    cache.mkdir(exist_ok=True)
    for z in map(int,args):
        rows=simulate(z)
        print(summarize(z,rows),flush=True)
        (cache/f'{z}.json').write_text(json.dumps(rows))
    if args:return
    base=REV.parent/'simulation/heater-charge-pulses.json'
    j=json.loads(base.read_text())['rows']
    data={z:[dict(x,within=(x['winding_rms_A']<=4 and x['converter_raw_min_V']>=9 and x['converter_raw_max_V']<=36 and max(x['cap_ripple_Arms'])<=x['cap_ripple_limit_A'] and max(x['cap_max_V'])<=16)) for x in j if x['corner']['series_ohm']==z/1000] for z in (0,33,68)}
    data.update({int(p.stem):json.loads(p.read_text()) for p in cache.glob('*.json')})
    assert {30,36,40,45,50}<=set(data)
    table=[summarize(z,data[z]) for z in sorted(data)]
    for a in table:print(a)
    sources=[base]+[TOOLS/f'check_{t}.py' for t in ('heater_charge_pulses','heater_parts','five_volt_heater_feed','main_winding_supply')]
    result=dict(warning='Warm load only. No switching, cold converter, precharge or fault proof. Use the same four load and four device cases as CB-241.',hardware_verified=False,
        inputs={str(p.relative_to(REV.parent)):sha256(p.read_bytes()).hexdigest() for p in sources},
        summary=table,runs=data)
    (REV/'evidence/heater-path.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':main(Path(sys.argv[1]),sys.argv[2:])
