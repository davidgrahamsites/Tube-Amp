"""Build or check the offline control screen. Only --save replaces the local receipt."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import rail
import logic

HERE=Path(__file__).resolve().parent
REF='../bridge-support/'
sys.path.insert(0,str(HERE/REF))
import bounds as prior

PARTS={
 'C469656':('RT0603BRD0722KL','R1 R2 R13'),
 'C2692823':('PTFR0603B43K2N9','R15'),
 'C705768':('RT0603BRD0733KL','R12 R16'),
 'C122538':('RT0603BRD07100KL','R8 R9 R10 R11 R14')}
INPUTS=['original.json',REF+'bounds.py',REF+'screen.json',REF+'offers.json',
        '../return-duration/resistors.json','logic.py','rail.py','review.py']


def read(p):
    return json.loads((HERE/p).read_bytes())


def fingerprint(p):
    return sha256((HERE/p).read_bytes()).hexdigest()


def excerpt():
    base=read('original.json')
    d=base['pins']
    assert d['U2']['part']=='TPA3128D2DAPR'
    assert d['U2']['code']=='C473362'
    for ref in PARTS['C122538'][1].split()+['R13']:
        assert d[ref]['code']=='C122538' and d[ref]['value']=='100k'
    assert d['R1']['code']==d['R2']['code']=='C469656'
    assert d['R12']['code']=='C705768'
    assert d['R3']['code']=='C861404'
    for k,wires in {
        'J4':'BENCH_15V SD_CMD','J5':'MUTE_CMD GND','R8':'BENCH_15V MODE_BD',
        'R9':'BENCH_15V FAULTZ','R10':'SD_CMD GND','R11':'SD_CMD SDZ',
        'R12':'SDZ GND','R13':'BENCH_15V MUTE_CMD','R14':'MUTE_CMD MUTE',
        'TP4':'FAULTZ','TP5':'SDZ','TP6':'MUTE'}.items():
        assert list(d[k]['pins'].values())==wires.split()
    for k,v in zip((1,2,3,12,13,14,15,17,18,19,31,32),
        'MODE_BD SDZ FAULTZ MUTE GND GND GND BENCH_15V BENCH_15V BENCH_15V BENCH_15V'.split()):
        assert d['U2']['pins'][str(k)]==v
    if fingerprint(base['file'])==base['sha256']:
        source=read(base['file'])
        for ref,q in d.items():
            candidate=source[ref]
            assert candidate['value']==q['value'] and candidate['pins']==q['pins']
            if 'land' in q:
                assert candidate['footprint']==q['land']
                assert candidate['fields']['Trial part']==q['part']
                assert candidate['fields']['China code']==q['code']
    else:
        print('The native design has moved. Using the recorded pin map excerpt.')
    notes=base['notes']
    if fingerprint(notes['file'])==notes['sha256']:
        assert all(s in (HERE/notes['file']).read_text() for s in notes['from'])
    return base['sha256']


def supplier():
    parts={}
    for src in [REF+'offers.json','../return-duration/resistors.json']:
        for row in read(src)['offers']:
            item=row['product']
            key=item['productCode']
            if key not in PARTS:continue
            model,refs=PARTS[key]
            assert item['productModel']==model and item['encapsulationModel']=='0603'
            assert item['theRatio']==item['convesionRatio']
            assert row['total']==row['Guangdong']>0
            parts[key]=dict(part=model,positions=refs.split(),source=src,link=row['url'],
                date=row['as_of_utc'],stock=row['total'],step=item['theRatio'],
                minimum=item['theRatio']*item['minBuyNumber'],page_CNY=row['page_price_CNY'])
    assert set(parts)==set(PARTS)
    return parts


def build():
    base=read(REF+'screen.json')
    assert json.loads(json.dumps(prior.control()))==base['control']
    assert prior.loss()==base['drop']
    rows=rail.compare()
    assert rail.V==prior.RAIL[1] and logic.LO==prior.RAIL[0]
    assert rail.PIN==prior.R100 and rail.SHUNT==prior.R33
    assert logic.WIRE==prior.CONTACT and logic.SINK==prior.I_HIGH
    return dict(module='T05-A 15 V standalone control study',hardware_verified=False,
        approved=False,order=False,inputs={p:fingerprint(p)for p in INPUTS},
        old_pin_map_sha256=excerpt(),china=supplier(),
        changed={'R13':['22k','BENCH_15V','MUTE_CMD'],'R15':['43.2k','MUTE','GND'],
                 'R16':['33k','MODE_BD','GND']},
        original=base['control'],logic=logic.logic(),power=logic.heat(),
        drop=dict(assumed_zero_leakage=True,linear_V=rail.V,chip_pF=list(rail.PF),
            command_pF=[0,100],samples=rows,
            failures={k:sum(q[k]>rail.LIMIT for q in rows)for k in rows[0]if k.endswith('_V')}),
        cable=rail.wire())


def main():
    assert __debug__
    data=build()
    target=HERE/'screen.json'
    if sys.argv[1:]==['--save']:
        target.write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
    elif len(sys.argv)>1:raise SystemExit('Use --save to update the local screen.')
    assert json.loads(target.read_text())==data
    print('Original input map, supplier codes and prior calculations confirmed.')
    print('Nine power falls. Counts over 300 mV',data['drop']['failures'])


if __name__=='__main__':
    main()
