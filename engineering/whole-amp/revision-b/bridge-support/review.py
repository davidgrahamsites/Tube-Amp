"""Join the public stock observations, one-stage parts, support circuit and drawing data."""
import argparse
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

import bounds
from offers import D, ITEMS

REV = D.parent
ENG = REV.parent.parent
SHOP = ENG/'component-selection/current-build'
RESULT = D/'screen.json'


def pins():
    pair = {20:21,24:23,26:27,30:29}
    names = ('MODSEL SDZ FAULTZ RINP RINN PLIMIT GVDD GAIN/SLV GND LINP LINN MUTE AM2 AM1 AM0 '
             'SYNC AVCC PVCC PVCC BSNL OUTNL GND OUTPL BSPL GND BSNR OUTNR GND OUTPR BSPR PVCC '
             'PVCC PAD').split()
    assert len(names) == 33
    for a,b in pair.items():
        assert names[a-1][:2] == 'BS' and names[b-1][:3] == 'OUT'
        assert names[a-1][2:] == names[b-1][3:]
    return dict(names=names,pairs=pair,land=bounds.land())


def price(row, tier):
    p = row['product']
    k = row['url'].split('/')[-1].split('.')[0]
    part,code,count,job = ITEMS[k]
    assert row['url'] == f'https://item.szlcsc.com/{k}.html'
    assert len(row['sha256']) == 64 and p['productModel'] == part and p['productCode'] == code
    assert row['total'] == row['Guangdong'] + row['Jiangsu']
    assert p['productUnit'] == '个' and p['productUnsealVendition'] == 'yes'
    step = p['theRatio']
    assert step == p['convesionRatio'] and step > 0
    minimum = p['minBuyNumber']*step
    qty = max(minimum,((count+step-1)//step)*step)
    assert p['isShowPrice'] and not p['productPriceList'] and p['minBuyNumber'] > 0
    assert p['maxBuyNumber'] in (None,-1) or qty//step <= p['maxBuyNumber']
    item = dict(part=part,fit=count,purpose=job,case=p['encapsulationModel'],stock=row['total'],
                shown=qty<=row['total'],minimum=minimum,step=step,quantity=qty,
                reference_CNY=row['page_price_CNY'],stated_at_quantity_CNY=None,
                factory_pack=p['productMinEncapsulationNumber'],pack_CNY=p['encaptionPrice'])
    if code == tier['code']:
        assert tier['mpn']==part and tier['url']==row['url'] and tier['stock']==row['total']
        assert tier['minimum_sales']==tier['step']==step==1
        assert not tier['guide'] and not tier['promotion'] and tier['retail_price_visible']
        breaks = []
        for v in tier['tiers']:
            assert v['thePrice']==v['productPrice'] and not v['isPriceLess']
            assert Decimal(str(v['thePrice']))*item['factory_pack']==Decimal(str(v['minEncapsulationUnitPrice']))
            breaks.append([v['startPurchasedNumber'],v['endPurchasedNumber'],v['thePrice']])
        chosen, = [r for r in breaks if r[0]<=qty and (r[1]==-1 or qty<=r[1])]
        item.update(breaks_CNY=breaks,stated_at_quantity_CNY=chosen[2])
    return code,item


def result():
    hashes = {}
    def source(path):
        data = path.read_bytes()
        hashes[str(path.relative_to(ENG))] = sha256(data).hexdigest()
        return json.loads(data) if path.suffix=='.json' else data.decode()

    for p in [D/'review.py',D/'bounds.py',D/'offers.py',REV/'shunt-parts/supplier.py',
              REV/'signal/leg_plan.py',REV/'kit/retail.py']:
        source(p)
    assert '1.5e-6' in source(REV/'signal/return_model.py')
    model = source(REV/'signal/temperature_transfer.py')
    assert all(t in model for t in ('tol,tol,.2,.05','0,.02])*m','sign*tol.bridge'))
    shutdown = source(REV/'evidence/jack-power.json')
    assert not shutdown['hardware_verified'] and not shutdown['automatic_play']
    bench = source(SHOP/'return-bridge-sample-parts.json')
    bridge = {p['supplier_code']:p for p in bench['rows']}
    pre = source(SHOP/'return-filter-fixture-parts.json')
    stage = source(SHOP/'passive-return-trial-parts.json')
    res = source(REV/'evidence/one-sources.json')
    assert not any(a['hardware_verified'] for a in [bench,pre,stage])
    parts = {p['supplier_code']:p for p in stage['one_stage_driver']['mainland_rows']}
    old = {p['supplier_code']:p for p in pre['rows']}
    assert old['C519500']['use']==3 and bridge['C85867']['use']==1
    assert {'C861404','C705788','C407950','C1740495'} <= parts.keys()
    assert any(x['code']=='C122538' and x['mpn']==ITEMS['123807'][0] for x in res['mainland'])
    catalog = source(REV/'return-parts/evidence/catalog.json')
    device, = [p for p in catalog['observations'] if p['query']==ITEMS['480090'][0]]
    assert device['http']=='200'
    tier, = device['offers']
    raw = source(D/'offers.json')
    assert not any(raw[k] for k in ('order','Shanghai_confirmed','payment_confirmed','quote'))
    data = dict(price(row,tier) for row in raw['offers'])
    assert len(data)==len(raw['offers'])==len(ITEMS)
    for code in parts.keys() & data.keys():
        assert parts[code]['part']==data[code]['part']
        assert parts[code]['use']==data[code]['fit']+int(code in ['C49678','C1842'])
    for code in bridge.keys() & data.keys():
        assert bridge[code]['part']==data[code]['part']
    assert data['C122538']['fit']==6 and data['C469656']['fit']==2 and data['C705768']['fit']==1
    return dict(release=False,hardware_verified=False,order=False,automatic_play=False,hashes=hashes,
        TI=pins(),control=bounds.control(),drop=bounds.loss(),analog=bounds.analog(),
        parts=data,bridge_tier_utc=device['retrieved_utc'])


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions for this verification.')
    parser = argparse.ArgumentParser(description=__doc__)
    arg = parser.add_mutually_exclusive_group(required=True)
    arg.add_argument('--save',action='store_true')
    arg.add_argument('--verify',action='store_true')
    r = parser.parse_args()
    data = result()
    content = json.dumps(data,ensure_ascii=False,indent=1,allow_nan=False)+'\n'
    if r.save:
        RESULT.write_text(content)
    assert content == RESULT.read_text()
    print(len(data['hashes']),'sources,',len(data['parts']),'listings,',
          data['control']['corners'],'control corners,',data['drop']['above'],'of',
          len(data['drop']['open_mute']),'rail falls above 0.30 V')
