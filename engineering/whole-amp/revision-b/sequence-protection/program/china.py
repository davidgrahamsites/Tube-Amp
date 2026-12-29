"""Bind public mainland catalog identities without placing an order."""
from pathlib import Path
from unittest.mock import patch
import argparse,sys
from divider import BASE,STORE,ph,FALSE,save
sys.path.insert(0,str(BASE/'shunt-parts'))
import supplier

# Catalog number -> exact model, LCSC order code, resistance, package, pieces.
PARTS={
    '3048528': ('PTFR0805B232RP9','C2849113',232,'0805',4),
    '21008410':('PTFR1206B12K0N9','C19700908',12000,'1206',36),
    '327433':  ('PTFR1206B2K49P9','C351475',2490,'1206',3),
    '327511':  ('PTFR0805B180RN9','C351603',180,'0805',3)
}
def inputs():
    return {p.name:ph.sha(p)for p in (Path(__file__),Path(supplier.__file__))}

def capture():
    # Adapter validates exact suffix and order code on every GET.
    with patch.dict(supplier.ITEMS,{n:item[:2]for n,item in PARTS.items()}):
        raw=[supplier.read_offer(n)for n in PARTS]
    return dict(**FALSE,inputs=inputs(),supplier='深圳市立创电子商务有限公司',offers=raw,
      one_amp_pieces={s[1]:s[4]for s in PARTS.values()},order=False,quote=False,
      Shanghai_delivery=None,WeChat_Pay_checkout=None,Alipay_checkout=None,
      tier_CNY=None,cart_quantity=None)

def check(d):
    assert d['inputs']==inputs() and len(d['offers'])==len(PARTS)
    assert d['one_amp_pieces']=={s[1]:s[4]for s in PARTS.values()}
    assert not d['order'] and not d['quote']
    assert all(d[k]is None for k in ('Shanghai_delivery','WeChat_Pay_checkout',
          'Alipay_checkout','tier_CNY','cart_quantity'))
    for (num,(mpn,code,r,size,count)),offer in zip(PARTS.items(),d['offers'],strict=True):
        assert offer['url']==f'https://item.szlcsc.com/{num}.html'
        item=offer['product']
        assert item['productModel']==mpn and item['productCode']==code
        assert item['encapsulationModel']==size
        assert offer['total']==offer['Guangdong']+offer['Jiangsu']
        assert len(offer['sha256'])==64 and offer['size_bytes']>0
        assert item['hasStockNow'] and offer['total']>=count
        print(mpn,code,count,offer['total'],item['minBuyNumber'],item['theRatio'],
              item['convesionRatio'],offer['page_price_CNY'])

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--capture',action='store_true')
    args=a.parse_args()
    name='china.json'
    if args.capture and (STORE/name).exists():
        raise SystemExit('Keep the dated receipt. Use the default offline check.')
    d=capture()if args.capture else ph.read(STORE/name)
    check(d)
    save(name,d,not args.capture)
