"""Source contracts and a local, deterministic result. Normal operation is offline."""
from hashlib import sha256
from pathlib import Path
import sys
import json
import limits
import steps
import stage

D=Path(__file__).resolve().parent
R=D.parent
T=R.parent/'return-carrier/revision-c'
SHOP={'C728583':'RT0603BRD0716K2L','C309653':'RT0603BRD073K3L','C860537':'RT0603BRB078K2L',
      'C86042':'GRM21BR71H224KA01L','C122538':'RT0603BRD07100KL','C178702':'EEUFR1H101',
      'C473362':'TPA3128D2DAPR','C19726':'BAT54SLT1G'}
INPUTS=['bridge-support/offers.json','bridge-support/offers.py','return-duration/resistors.json',
        'control-margin/bias.py','control-loss/rail.py','control-recovery/parts.py',
        'control-recovery/results.json','control-recovery/parts.json','shunt-parts/supplier.py']


def read(p):return json.loads(p.read_bytes())


def digest(p):return sha256(p.read_bytes()).hexdigest()


def board():
    seal=read(T/'evidence/seal.json')
    assert not seal['hardware_verified'] and not seal['release']
    for path,token in seal['files'].items():assert digest(T/'board'/path)==token
    src=T/'evidence/intent.json'
    assert digest(src)==seal['evidence']['intent.json']
    cfg=read(src)
    u=cfg['U2']
    assert u['value']==u['fields']['Trial part']==SHOP[u['fields']['China code']]=='TPA3128D2DAPR'
    assert [u['pins'][k]for k in ('1','2','3','12','17','18','19','31','32')]==[
        'MODE_BD','SDZ','FAULTZ','MUTE']+['BENCH_15V']*5
    nodes={'J4':'BENCH_15V SD_CMD','J5':'MUTE_CMD GND','R8':'BENCH_15V MODE_BD',
           'R9':'BENCH_15V FAULTZ','R10':'SD_CMD GND','R11':'SD_CMD SDZ','R12':'SDZ GND',
           'R13':'BENCH_15V MUTE_CMD','R14':'MUTE_CMD MUTE','R15':'MUTE GND','R16':'MODE_BD GND'}
    for key,pins in nodes.items():assert list(cfg[key]['pins'].values())==pins.split()
    assert [cfg[f'R{r}']['value']for r in range(8,17)]=='100k 100k 100k 100k 33k 22k 100k 43.2k 33k'.split()
    for key in ('C21','C24'):assert cfg[key]['fields']['Trial part']=='EEUFR1H101'
    return dict(order_code=u['value'],board_files=len(seal['files']),retained=True)


def listings():
    out={}
    for p in (D/'parts.json',R/'bridge-support/offers.json',R/'return-duration/resistors.json',
              R/'control-recovery/parts.json'):
        data=read(p)
        for row in data.get('offers',data.get('items',[])):
            item=row['product']
            tag=item['productCode']
            if tag not in SHOP:continue
            assert item['productModel']==SHOP[tag]
            assert item['minBuyNumber']==1 and item['theRatio']==item['convesionRatio']
            assert row['url'].startswith('https://item.szlcsc.com/')
            out[tag]=dict(model=item['productModel'],package=item['encapsulationModel'],
                          step=item['theRatio'],displayed_CNY=row['page_price_CNY'],
                          seller=row['url'],as_of=row['as_of_utc'])
    assert out.keys()==SHOP.keys()
    return out


def build():
    files=[D/n for n in ('limits.py','stage.py','steps.py','mainland.py','parts.json','receipt.py')]
    files.extend(R/n for n in INPUTS)
    files.extend(T/'evidence'/k for k in ('intent.json','seal.json'))
    old=read(R/'control-recovery/results.json')
    assert old['hardware_verified']is False and old['release']is False
    caps=old['trial']['150']['faces']['mute']
    return dict(scope='Conditional logic study only',release=False,order=False,
      hardware_verified=False,operation_authorized=False,board=board(),
      sha256={str(p.relative_to(R.parent)):digest(p)for p in files},
      exact_sources=listings(),prior=limits.reference(),
      earlier_clamp=dict(illustrative_knee_V=old['illustrative_only']['mute']['150']['cold_stress']['high_V'],
                         upper_uA=caps['upper_uA'],required_reverse_limit_uA=8.),
      trial_values_ohm=limits.VALUES,
      conditions=dict(rail_V=[limits.FLOOR,limits.V],up_V_ms=limits.UP/1e3,down_V_ms=limits.RATE/1e3,
          unannounced_drop_us=50,near_limit_uA=50.,extra_wire_pF=150,cap_nF=[145,300],within_pF=5,
          contact_closed_max=limits.WIRE,open_min=limits.OPEN,probe_min=limits.PROBE,service_percent=1.),
      necessary=limits.minimum_input(),trial=limits.make_case(),supervised=stage.stage(),
      undersized_cap=limits.small_cap_fault(),
      checks={str(n):dict(normal=steps.run(n),supervised=steps.controlled(n))for n in (512,1024)})


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable checks')
    path=D/'results.json'
    text=json.dumps(build(),ensure_ascii=False,allow_nan=False,indent=1)+'\n'
    if sys.argv[1:]==['--save']:path.write_text(text)
    elif sys.argv[1:]:raise SystemExit('Unexpected arguments')
    if path.read_text()!=text:raise RuntimeError('Inputs or receipt changed')
    print('Sealed C study, device identities, China evidence, two control states and failures checked.')
