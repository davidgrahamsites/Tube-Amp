"""Verify sealed T05-B inputs. Collect compact evidence without changing the boards."""
import sys
import json
from pathlib import Path
from hashlib import sha256
from importlib.util import module_from_spec,spec_from_file_location
import electrical as e
import transient

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
B=ROOT.parent/'return-carrier/revision-b'
REFS=['control-margin/record.py','control-margin/bias.py','control-margin/results.json',
      'control-loss/rail.py','bridge-support/offers.json','bridge-support/offers.py',
      'return-duration/resistors.json','shunt-parts/supplier.py']
PARTS=dict(C19726='BAT54SLT1G',C47546='BAT54S,215',C861338='RT0603BRD0734K8L',
           C861068='RT0603BRD07102KL',C95204='RT0603BRD0710KL',C2692823='PTFR0603B43K2N9',
           C122538='RT0603BRD07100KL',C705768='RT0603BRD0733KL',C861404='RT0603BRD0743K2L')


def read(path):
    return json.loads(path.read_bytes())


def sources():
    found={}
    for src,key in [(HERE/'parts.json','items'),(ROOT/'bridge-support/offers.json','offers'),
                    (ROOT/'return-duration/resistors.json','offers')]:
        entries=read(src)
        assert all(entries[k]is False for k in ('order','quote') if k in entries)
        for r in entries[key]:
            item=r['product']
            code=item['productCode']
            if code not in PARTS:continue
            assert PARTS[code]==item['productModel'] and item['minBuyNumber']==1
            assert item['theRatio']==item['convesionRatio'] and r['page_price_CNY']>0
            assert r['url'].startswith('https://item.szlcsc.com/')
            assert item['encapsulationModel']==('SOT-23'if code in ('C19726','C47546')else '0603')
            found[code]=dict(model=PARTS[code],step=item['theRatio'],shown_CNY=r['page_price_CNY'],
                             url=r['url'],as_of_utc=r['as_of_utc'])
    assert found.keys()==PARTS.keys()
    return found


def sealed():
    spec=spec_from_file_location('earlier_record',ROOT/'control-margin/record.py')
    earlier=module_from_spec(spec)
    spec.loader.exec_module(earlier)
    design=earlier.reference(B,'intent.json')
    assert design['U2']['value']=='TPA3128D2DAPR'
    assert [design['U2']['pins'][n]for n in ('1','2','3','12')]==['MODE_BD','SDZ','FAULTZ','MUTE']
    for key,names in dict(R8='BENCH_15V MODE_BD',R9='BENCH_15V FAULTZ',R10='SD_CMD GND',
          R11='SD_CMD SDZ',R12='SDZ GND',R13='BENCH_15V MUTE_CMD',R14='MUTE_CMD MUTE',
          R15='MUTE GND',R16='MODE_BD GND',J4='BENCH_15V SD_CMD',J5='MUTE_CMD GND').items():
        assert list(design[key]['pins'].values())==names.split()
    assert [design[f'R{k}']['value']for k in range(8,17)]=='100k 100k 100k 100k 33k 22k 100k 43.2k 33k'.split()
    previous=read(ROOT/'control-margin/results.json')['cases']
    trials={}
    for name,q in e.BASE.items():
        prior=previous[name]['dc']['high']
        hot=e.heat(q,0.)['high']
        assert abs(prior['total_mW']-hot['total_mW'])<1e-10
        assert all(abs(prior['R_mW'][k]-v)<1e-10 for k,v in hot['R_mW'].items())
        trials[name]=prior['total_mW']
    return trials


def digest():
    files=[HERE/k for k in ('electrical.py','transient.py','parts.py','parts.json','record.py')]
    files.extend(ROOT/k for k in REFS)
    files.extend(B/'evidence'/k for k in ('seal.json','intent.json'))
    return {str(k.relative_to(ROOT.parent)):sha256(k.read_bytes()).hexdigest()for k in files}


def build():
    baseline=sealed()
    assumptions=dict(steady_V=[e.FLOOR,e.V],slew_V_ms=e.S*1e-3,tolerance_percent=1,
        closed_max_ohm=e.WIRE,open_min_ohm=e.OPEN,probe_min_ohm=e.PROBE,high_sink_uA=e.bias.HI*1e6,
        near_limit_uA=e.I*1e6,reverse_per_junction_uA=e.J*1e6,
        absolute_limit_V=.3,barrier_V=e.DROP,wire_pF=e.CABLE*1e12,
        pin_to_rail_within_pF=e.CX*1e12,added_per_junction_pF=e.D*1e12)
    cases={k:dict(R10_R13_R15_feed_other_shunts_ohm=q,dc={n:e.dc(n,q)for n in e.NAMES},
                  start=e.floating(q),heat=e.heat(q))for k,q in e.CANDIDATES.items()}
    checks={str(p):dict(faces={n:e.barrier(n,p)for n in e.NAMES},
                release={n:e.released(n,p)for n in ('sdz','mute')},
                equal_capacitor=e.feedforward(p))for p in (100,150)}
    return dict(scope='Standalone T05 control sensitivity. No connections or circuit release.',
            release=False,hardware_verified=False,operation_authorized=False,order=False,
            sources=digest(),mainland=sources(),assumptions=assumptions,
            prior_high_mW=baseline,passive_divider=e.divider(),options=cases,trial=checks,
            failures=dict(B_with_2uA=e.dc('mute',e.B,2e-6),trial_12uA=e.dc('sdz',e.TRIAL,12e-6)),
            illustrative_only=dict(first=transient.check(512),second=transient.check(1024),
                mute=transient.experiment()))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    path=HERE/'results.json'
    out=json.dumps(build(),ensure_ascii=False,indent=1,allow_nan=False)+'\n'
    if sys.argv[1:]==['--save']:path.write_text(out)
    elif len(sys.argv)>1:raise SystemExit('Unexpected argument')
    if path.read_text()!=out:raise RuntimeError('Prior inputs or calculation changed')
    print('T05-B sealed inputs, previous loads, nine China listings and recovery evidence checked.')
