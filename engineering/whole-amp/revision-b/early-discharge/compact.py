"""Compare the proposed 350 V Yageo string to the first 400 V trial. V, W, mm."""
from pathlib import Path
from hashlib import sha256
import sys,json
from math import isclose

import resistors as r

D=Path(__file__).resolve().parent
MODEL='MF0207FTE52-1M'
PART=(1e6,350.,.6,155.)
PITCH=[15.24,15.24,11.43]


def derive():
    ref=json.loads((D/'results.json').read_bytes())
    item=next(q for q in json.loads((D/'china.json').read_bytes())['rows']if q['model']==MODEL)
    assert item['record']['productCode']=='C1373811' and item['record']['theRatio']==50
    assert item['total']==16050 and item['display_CNY']==.0776
    cases=r.branch((PART,)*3,ref['design']['drop_V'])
    old=ref['design']['options']['equal1M']
    assert {k:v for k,v in cases.items()if k!='faults'}=={k:v for k,v in old.items()if k!='faults'}
    for key,trial in cases['faults'].items():
        a=old['faults'][key]
        for k,v in trial.items():
            if not isinstance(v,dict):
                assert a[k]==v
                continue
            assert all(v[f]==a[k][f]for f in ('max_V','max_W'))
            assert isclose(v['min_margin_V'],a[k]['min_margin_V']-50)
            assert v['min_at_100C_W']>0 and v['min_margin_V']>0
    worst=cases['faults']['short_1']['at550']
    assert isclose(worst['max_V'],550*1.05/(.95+1.05))
    assert isclose(worst['max_W'],(550/2)**2/950000)
    lands={ref:dict(pitch_mm=pitch,pad_gap_mm=pitch-1.8,lead_room_each_mm=(pitch-6.8)/2)
            for ref,pitch in zip(('R550','R551','R552'),PITCH,strict=True)}
    assert all(x['pad_gap_mm']>8 for x in lands.values())
    return dict(operation_authorized=False,release=False,hardware_verified=False,
        grade=MODEL,sku=item['record']['productCode'],maker='https://www.yageogroup.com/component-documentation/download/specsheet/MF0207FTE52-1M#page=3',
        spec=dict(ohm=PART[0],working_V=PART[1],W_at70=PART[2],derate_to_zero_C=PART[3],
             TCR_ppm_K=50,tolerance_percent=1,length_mm=[5.8,6.8],diameter_mm=[2.2,2.6],lead_mm=[.50,.60]),
        power_at100_W=.6*(155-100)/(155-70),lands=lands,pad_mm=1.8,drill_mm=1.,
        fixed_voltage_drop_V=ref['design']['drop_V'],new_branch=cases,floor_limit_V=ref['inputs']['floor_V'],
        limits=ref['limits']['arms']['no_preload'],electrical_equivalence='Same resistances. Static and lumped RC only.',
        hashes={p.name:sha256(p.read_bytes()).hexdigest()for p in
            (D/'resistors.py',D/'results.json',D/'china.json',Path(__file__))})


if __name__=='__main__':
    result=derive()
    dest=D/'compact-350.json'
    if sys.argv[1:]==['--write']:
        dest.write_text(json.dumps(result,ensure_ascii=False,indent=1,allow_nan=False)+'\n')
    elif sys.argv[1:]:
        raise SystemExit('Use --write to update this local evidence only')
    assert result==json.loads(dest.read_bytes())
    print('compact.py',result['new_branch']['faults']['short_1']['at550'])
