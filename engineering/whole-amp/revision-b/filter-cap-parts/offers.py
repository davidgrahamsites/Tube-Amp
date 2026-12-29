"""Capture the seven exact public mainland pages. Preserve unit, stock and price separately."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent/'shunt-parts'))
from supplier import PublicItem

ITEMS = {
    '983940': ('GRM31MR71H684KA88L', 'C913621'),
    '2233': ('1206B684K500NT', 'C1881'),
    '291252': ('CL31B684KBHNNNE', 'C307578'),
    '6567181': ('GRM31MR72A684KA35K', 'C5646268'),
    '1054247': ('1812B684K251NT', 'C967615'),
    '56121978': ('MKP684J2EC51GB20N0R', 'C53133389'),
    '8180586': ('KP684J2G2008', 'C7212184'),
}


def observe(number):
    url = 'https://item.szlcsc.com/'+number+'.html'
    result = subprocess.run(['curl', '--silent', '--show-error', '--compressed', '--fail',
        '--max-time', '30', '-w', '\n%{http_code}', url], capture_output=True, check=True)
    body, _, status = result.stdout.rpartition(b'\n')
    assert status == b'200'
    page = PublicItem()
    page.feed(body.decode())
    data = json.loads(''.join(page.fragments))['props']['pageProps']
    w = data['webData']
    r = w['productRecord']
    assert str(r['productId']) == number and (r['productModel'],r['productCode']) == ITEMS[number]
    keys = ('productModel','productCode','productGradePlateName','productName','productUnit',
            'encapsulationModel','minBuyNumber','theRatio','convesionRatio','productMinEncapsulationNumber',
            'productUnsealVendition','isShowPrice','encaptionPrice','hasStockNow')
    offer = dict(url=url,checked_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                 page_generated=data['pageGeneratedAt'],page_sha256=sha256(body).hexdigest(),
                 product={k:r[k] for k in keys}, Guangdong=w['gdWarehouseStockNumber'],
                 Jiangsu=w['jsWarehouseStockNumber'], total=w['totalStockNumber'],
                 page_price_CNY=data['price'] if r['isShowPrice'] else None,
                 maker_sheet='https://atta.szlcsc.com'+w['pdfFileDetailVO']['fileUrl'])
    print(r['productCode'], offer['Guangdong'], offer['Jiangsu'], offer['total'],
          offer['page_price_CNY'], flush=True)
    return offer


def refresh():
    rows = []
    for k in ITEMS:
        if rows:
            time.sleep(1.5)
        rows.append(observe(k))
    receipt = dict(channel='LCSC China',offers=rows,price_at_two_CNY=None,Shanghai_delivery=None,
                   Alipay_checkout=None,WeChat_Pay_checkout=None,order=False,hardware_verified=False)
    (D/'offers.json').write_text(json.dumps(receipt, indent=1, ensure_ascii=False, allow_nan=False)+'\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--refresh',action='store_true',required=True)
    p.parse_args()
    refresh()
