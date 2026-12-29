"""Verify one local offer snapshot against the original bridge, carrier and matched audio trials."""
import argparse
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from cap_math import selection, stress
from offers import D, ITEMS

R = D.parent
ROOT = R.parent.parent
SAMPLE = ROOT/'component-selection/current-build/return-bridge-sample-parts.json'
RESULT = D/'screen.json'


def pack(row):
    p = row['product']
    number = row['url'].split('/')[-1].split('.')[0]
    assert ITEMS[number] == (p['productModel'],p['productCode'])
    assert row['url'] == f'https://item.szlcsc.com/{number}.html'
    assert row['maker_sheet'].startswith('https://atta.szlcsc.com/')
    assert p['productUnit'] == '个' and p['productUnsealVendition'] == 'yes'
    assert len(row['page_sha256']) == 64 and p['productName'].startswith('680nF')
    assert row['total'] == row['Guangdong']+row['Jiangsu']
    assert p['isShowPrice'] and row['page_price_CNY'] > 0
    step = p['theRatio']
    assert step == p['convesionRatio'] and step > 0 and p['minBuyNumber'] > 0
    minimum = p['minBuyNumber']*step
    qty = step*max(p['minBuyNumber'], (2+step-1)//step)
    trial = Decimal(str(row['page_price_CNY']))*qty
    assert qty >= max(2,minimum) and qty % step == 0
    return dict(part=p['productModel'],step_pcs=step,minimum_pcs=minimum,
                pack_to_cover_two=qty,indicative_product_CNY=str(trial),
                warehouse_total_pcs=row['total'],enough_shown=row['total']>=qty,
                confirmed_tier_CNY=None,order=False)


def result():
    stamp = {}
    def data(path):
        raw = path.read_bytes()
        stamp[str(path.relative_to(ROOT))] = sha256(raw).hexdigest()
        return json.loads(raw) if path.suffix == '.json' else None

    for p in [D/'review.py',D/'offers.py',D/'cap_math.py',R/'shunt-parts/supplier.py',
              R/'kit/retail.py',R/'return-ripple/trials.py']:
        data(p)
    original = data(SAMPLE)
    assert not original['hardware_verified'] and original['order_now_pcs'] == 0
    item, = [v for v in original['rows'] if v['part'] == ITEMS['983940'][0]]
    assert item['use'] == 2 and '1206' in item['item']
    older = original['offers'][item['supplier_code']]['mainland_listing']
    assert older['sku'] == 'C913621' and older['guangdong_loose_pcs'] == older['jiangsu_loose_pcs'] == 0
    stock = data(D/'offers.json')
    assert not stock['order'] and not stock['hardware_verified']
    assert all(stock[k] is None for k in ('price_at_two_CNY','Shanghai_delivery','Alipay_checkout','WeChat_Pay_checkout'))
    options = {v['product']['productCode']:pack(v) for v in stock['offers']}
    assert len(options) == len(stock['offers']) == len(ITEMS)
    assert set(options) == {v[1] for v in ITEMS.values()}
    trial = data(R/'evidence/choke-fitted.json')
    ripple = data(R/'return-ripple/evidence/ripple.json')
    pairing = data(R/'carrier-match/evidence/pairing.json')
    for record in (trial,ripple,pairing):
        assert not record['release'] and not record['hardware_verified']
    return dict(release=False,hardware_verified=False,order=False,inputs=stamp,parts=options,
                selection=selection(pairing),stress=stress(ripple,trial))


def main():
    if not __debug__:
        raise RuntimeError('Enable checks before running this comparison.')
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--save',action='store_true')
    mode.add_argument('--verify',action='store_true')
    args = p.parse_args()
    r = result()
    output = json.dumps(r,indent=1,ensure_ascii=False,allow_nan=False)+'\n'
    if args.save:
        RESULT.write_text(output)
    assert RESULT.read_text() == output
    print('Verified',len(r['parts']),'mainland listings,',r['stress']['audio_cases'],
          'audio cases and',r['stress']['spectra'],'carrier comparisons.')
    for k,v in r['parts'].items():
        print(k, v['minimum_pcs'], v['warehouse_total_pcs'], v['indicative_product_CNY'])


if __name__ == '__main__':
    main()
