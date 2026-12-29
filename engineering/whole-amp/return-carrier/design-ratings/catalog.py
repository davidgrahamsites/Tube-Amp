"""Join exact part numbers and China codes to local, historical price observations."""
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
import json
ROOT = Path(__file__).resolve().parents[2]


def records(node):
    if isinstance(node, list):
        for item in node:
            yield from records(item)
    elif isinstance(node,dict):
        p=node.get('record') or node.get('product')
        if isinstance(p,dict) and p.get('productCode'):
            yield (p['productCode'], p.get('productModel')), dict(
                date=(node.get('checked') or node.get('as_of_utc') or node.get('checked_utc') or '')[:10],
                price=node.get('display_CNY',node.get('page_price_CNY')),
                url=node.get('page') or node.get('url'), observed_pcs=node.get('total'),
                description=p.get('productName',''))
        else:
            for item in node.values():
                yield from records(item)


def prices():
    choices={}
    files=['revision-b/bridge-support/offers.json','revision-b/return-control/evidence/*.json',
           'revision-b/control-*/parts.json','revision-b/control-ratings/alternate.json',
           'revision-b/return-duration/*.json','revision-b/return-safing/evidence/*.json',
           'revision-b/filter-cap-parts/offers.json','revision-b/transition-fix/*.json',
           'revision-b-layout/carrier-feed/evidence/*.json','return-carrier/revision-g/transitions/evidence/e96-parts.json',
           'return-carrier/resistor-grade/offers.json','return-carrier/timing/evidence/*.json',
           'return-carrier/feedback-layout/evidence/34318.json','return-carrier/revision-k/evidence/921*.json']
    for pattern in files:
        for path in sorted(ROOT.glob(pattern)):
            if path.stat().st_size>2_000_000: continue
            for key,item in records(json.loads(path.read_text())):
                if not item['url'] or not item['price'] or not item['url'].startswith('https://item.szlcsc.com/'):
                    continue
                if key not in choices or choices[key]['date']<item['date']:
                    choices[key]=dict(item,source=str(path.relative_to(ROOT)))
    return choices


def crosswalk(items):
    groups=defaultdict(list)
    for ref,p in items.items():
        if not p['pad_only']:
            groups[p['fields']['China code'],p['fields']['Trial part']].append(ref)
    seen=prices()
    seen.update(other_prices())
    out=[]
    for key,refs in sorted(groups.items()):
        row=seen.get(key,{})
        qty=len(refs)
        trial=bool({'C6','C9'} & set(refs))
        price=row.get('price')
        line=str(qty * Decimal(str(price))) if price and not trial else ''
        out.append(dict(code=key[0],mpn=key[1],count=qty,refs=' '.join(sorted(refs)),
            values=' / '.join(sorted({items[ref]['value'] for ref in refs})),
            status='FIT example' if trial else 'K design',display_CNY=price or '',
            reference_CNY=line,observed_pcs=row.get('observed_pcs',''),
            date=row.get('date',''),description=row.get('description',''),
            url=row.get('url',''),source=row.get('source',''),approved_qty=0))
    return out


def other_prices():
    import csv
    out={}
    s='revision-b-layout/build-review/evidence/cost.csv'
    with (ROOT/s).open() as f:
        a,=[r for r in csv.DictReader(f) if r['code']=='C407950']
    out[a['code'],a['mpn']]=dict(date=a['checked'],price=a['display_cny'],url=a['lead'],
        observed_pcs=a['stock_snapshot'],description='47 µF 50 V',source=s)
    s='../component-selection/evidence/mainland-parts.json'
    b,=[r for r in json.loads((ROOT/s).read_text())['parts'] if r['szlcsc_code']=='C882649']
    out[b['szlcsc_code'],b['part_number']]=dict(date=b['page_generated_utc'][:10],
        price=b['reference_starting_cny_per_piece'],url=b['source'],observed_pcs=b['guangdong_retail_pieces']+b['jiangsu_retail_pieces'],
        description=b['role'],source=s)
    s='revision-b/return-parts/evidence/catalog.json'
    for batch in json.loads((ROOT/s).read_text())['observations']:
        for row in batch.get('offers',[]):
            if row['code']=='C1331073':
                tier,=[z for z in row['tiers'] if z['startPurchasedNumber']<=2<=z['endPurchasedNumber']]
                out[row['code'],row['mpn']]=dict(date=batch['retrieved_utc'][:10],
                    price=tier['thePrice'],url=row['url'],observed_pcs=row['stock'],
                    description=row['title'],source=s)
    return out
