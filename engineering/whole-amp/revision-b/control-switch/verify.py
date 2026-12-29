"""Bind the trial to the C controls and exact mainland catalog rows. Offline by default."""
from pathlib import Path
import sys
import json
import design
import paths
import pulse
import mainland

D=Path(__file__).resolve().parent
R=D.parent
sys.path.insert(1,str(R/'control-bounds'))
import receipt as earlier

FILES=['bridge-support/offers.json','return-duration/resistors.json',
       'control-bounds/parts.json','control-recovery/parts.json','control-switch/parts.json']
ROWS={'C122538':('RT0603BRD07100KL',4),'C705768':('RT0603BRD0733KL',5),
      'C469656':('RT0603BRD0722KL',1),'C49678':('CC0805KRX7R9BB104',1),
      'C861404':('RT0603BRD0743K2L',6),'C705788':('RT0603BRD075K11L',1),
      'C95204':('RT0603BRD0710KL',2),'C309653':('RT0603BRD073K3L',3),
      'C861338':('RT0603BRD0734K8L',10),'C861068':('RT0603BRD07102KL',5)}
ROWS.update({code:(model,n)for model,code,n,_ in mainland.ITEMS.values()})


def sources():
    out={}
    for path in FILES:
        data=earlier.read(R/path)
        for row in data.get('offers',data.get('items',[])):
            x=row['product']
            code=x['productCode']
            if code not in ROWS:continue
            assert x['productModel']==ROWS[code][0]
            assert code not in out and x['minBuyNumber']==1
            assert x['theRatio']==x['convesionRatio']
            assert row['url'].startswith('https://item.szlcsc.com/')
            out[code]=dict(part=x['productModel'],package=x['encapsulationModel'],
                listed_min=x['minBuyNumber'],multiple=x['theRatio'],count=ROWS[code][1],
                displayed_CNY=row['page_price_CNY'],as_of=row['as_of_utc'],source=row['url'])
    assert out.keys()==ROWS.keys()
    return out


def build():
    old=earlier.read(R/'control-bounds/results.json')
    assert not any(old[k]for k in ('release','hardware_verified','operation_authorized','order'))
    parts=sources()
    src=[D/file for file in ('paths.py','pulse.py','design.py','verify.py','mainland.py','test_switch.py')]
    src.extend(R/k for k in FILES+['control-recovery/parts.py','control-bounds/receipt.py',
                                   'control-bounds/results.json'])
    src.extend(earlier.T/'evidence'/k for k in ('intent.json','seal.json'))
    return dict(scope='Fast loss thought experiment. Fast direct shunts lack series protection.',
        release=False,operation_authorized=False,order=False,hardware_verified=False,
        design_accepted=False,board=earlier.board(),
        sha256={str(f.relative_to(R.parent)):earlier.digest(f)for f in src},
        exact_sources=parts,count=sum(r['count']for r in parts.values()),
        old_trial=old['trial']['drop_50us_220nF'],original=old['prior']['high_mW'],
        limits=paths.fixed_feed(),reference=paths.ref(),
        conditions=dict(rail_V=[paths.MIN,paths.V],fall_V_ms=paths.S/1e3,
            probe_Mohm=10,open_Mohm=1,closed_ohm=33,wire_pF=150,coupled_pF=5,
            total_nF=[2.,2.5],input_uA=50,extra_uA=5,gate_pC=75,service_percent=1,
            comparator_us=2.,slow_gate_us=5.5,fast_gate_us=2.),
        simple_pins=paths.pin(),simple_loss={n:paths.discharge(n)for n in paths.NAMES},
        priority=design.proposed(),numerical={str(n):dict(single=pulse.steps(n),
            pairs=pulse.priority_cases(n))for n in (2400,4800)})


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Checks must be active')
    data=build()
    result=D/'results.json'
    text=json.dumps(data,allow_nan=False,ensure_ascii=False,indent=1)+'\n'
    if sys.argv[1:]==['--save']:result.write_text(text)
    elif sys.argv[1:]:raise SystemExit('Unexpected arguments')
    if result.read_text()!=text:raise RuntimeError('Inputs or result changed')
    print('Sealed board checked. Source rows',len(data['exact_sources']),'installed count',data['count'])
    print('Keep on hold. No TI approval for unprotected shunts.')
