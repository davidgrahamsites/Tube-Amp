"""Check sealed inputs and write or compare the local analytic receipt."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import bias
import dynamic

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
A=ROOT.parent/'return-carrier'
B=A/'revision-b'
BASIS={'C705768':('RT0603BRD0733KL','R12'),'C469656':('RT0603BRD0722KL','R1'),
       'C394543':('PTFR0603B5K10N9','R4'),'C394535':('PTFR0603B10K0N9','R6'),
       'C122538':('RT0603BRD07100KL','R8')}


def read(path):
    return json.loads(path.read_bytes())


def stamp(path):
    return sha256(path.read_bytes()).hexdigest()


def reference(root,name):
    doc=read(root/'evidence/seal.json')
    assert doc['release'] is False and doc['hardware_verified'] is False
    for path,key in doc['files'].items():
        assert stamp(root/'board'/path)==key,path
    src=root/'evidence'/name
    assert stamp(src)==doc['evidence'][name]
    return read(src)


def parts(base):
    out={}
    for path in [ROOT/'return-duration/resistors.json',ROOT/'bridge-support/offers.json']:
        for item in read(path)['offers']:
            p=item['product']
            code=p['productCode']
            if code not in BASIS:continue
            model,ref=BASIS[code]
            assert p['productModel']==model==base[ref]['fields']['Trial part']
            assert base[ref]['fields']['China code']==code and p['encapsulationModel']=='0603'
            assert p['theRatio']==p['convesionRatio'] and p['minBuyNumber']==1
            assert item['total']==item['Guangdong'] and item['total']>=p['theRatio']
            assert '100mW'in p['productName']
            out[code]=dict(model=model,code=code,basis=ref,stock=item['total'],
                minimum_step=p['theRatio'],shown_CNY=item['page_price_CNY'],
                seller=item['url'],sheet=item['maker_sheet'],date=item['as_of_utc'])
    assert out.keys()==BASIS.keys()
    return out


def build():
    a=reference(A,'pin-map.json')
    b=reference(B,'intent.json')
    assert len(a)==59 and len(b)==61 and set(b)-set(a)=={'R15','R16'}
    for k,r in a.items():assert r['pins']==b[k]['pins']
    assert b['U2']['value']=='TPA3128D2DAPR'
    assert all(b['U2']['pins'][k]==v for k,v in {'1':'MODE_BD','2':'SDZ','3':'FAULTZ','12':'MUTE',
        '13':'GND','14':'GND','15':'GND','17':'BENCH_15V','18':'BENCH_15V','19':'BENCH_15V',
        '31':'BENCH_15V','32':'BENCH_15V'}.items())
    for ref,nodes in dict(J4='BENCH_15V SD_CMD',J5='MUTE_CMD GND',R8='BENCH_15V MODE_BD',
        R9='BENCH_15V FAULTZ',R10='SD_CMD GND',R11='SD_CMD SDZ',R12='SDZ GND',
        R13='BENCH_15V MUTE_CMD',R14='MUTE_CMD MUTE',R15='MUTE GND',R16='MODE_BD GND',
        C21='BENCH_15V GND',C24='BENCH_15V GND').items():
        assert list(b[ref]['pins'].values())==nodes.split()
    assert [b['R'+str(i)]['value']for i in range(8,17)]=='100k 100k 100k 100k 33k 22k 100k 43.2k 33k'.split()
    assert b['C21']['value']==b['C24']['value']=='100u'
    assert a['R13']['value']=='100k'
    files=[HERE/k for k in ('bias.py','dynamic.py','record.py')]
    files.extend(ROOT/k for k in ('control-loss/rail.py','control-loss/screen.json',
                                  'bridge-support/offers.json','return-duration/resistors.json'))
    files.extend([A/'evidence/seal.json',B/'evidence/seal.json'])
    prior=read(ROOT/'control-loss/screen.json')
    cases={k:dict(dc=bias.screen(vals),transient=dynamic.run(vals))for k,vals in bias.OPTIONS.items()}
    assert abs(cases['B']['transient']['ramps'][0]['mute_V']-prior['cable']['scan'][-1]['mute_V'])<1e-12
    return dict(scope='Standalone 15 V control comparison. No operation or board change.',
        release=False,hardware_verified=False,operation_authorized=False,
        source_sha256={str(f.relative_to(ROOT.parent)):stamp(f)for f in files},
        cases=cases,parts=parts(b),assumptions=dict(rail_V=[bias.FLOOR,bias.V],
            closed_ohm=bias.WIRE,open_ohm=bias.OPEN,probe_ohm=bias.PROBE,
            service_resistance_fraction=.01,high_sink_uA=50.,forced_low_source_uA=50.,
            ideal_net_discharge_A=2*100e-6*dynamic.RATE))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    path=HERE/'results.json'
    text=json.dumps(build(),indent=1,allow_nan=False)+'\n'
    if sys.argv[1:]==['--save']:path.write_text(text)
    elif len(sys.argv)>1:raise SystemExit('Unexpected option')
    assert path.read_text()==text
    print('Both sealed file sets, five China listings, four circuit variants and local receipt checked.')
