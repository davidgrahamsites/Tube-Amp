"""Snapshot named public LCSC China pages. Never sign in or submit an order."""
from datetime import datetime, timezone
from hashlib import sha256
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent/'shunt-parts'))
from supplier import PublicItem

# Seller ID -> maker part, seller code, fitted count, purpose.
ITEMS = {
    '480090': ('TPA3128D2DAPR', 'C473362', 1, 'Bridge'),
    '123807': ('RT0603BRD07100KL', 'C122538', 6, 'Control'),
    '742288': ('RT0603BRD0733KL', 'C705768', 1, 'SDZ shunt'),
    '476220': ('RT0603BRD0722KL', 'C469656', 2, 'Midpoint'),
    '115871': ('RC0603FR-075K6L', 'C114627', 1, 'Gain'),
    '87218': ('GRM21BR71H224KA01L', 'C86042', 4, 'Bootstrap'),
    '87043': ('GCM31MR71H105KA55L', 'C85867', 2, 'GVDD and AVCC'),
    '50686': ('CC0805KRX7R9BB104', 'C49678', 3, 'AVCC and PVCC'),
    '2194': ('0805CG821J500NT', 'C1842', 2, 'PVCC'),
    '190095': ('EEUFR1H101', 'C178702', 2, 'PVCC bulk'),
    '266755': ('C241J155J2SC000', 'C280291', 2, 'Signal input'),
    '431231': ('MEB155J063D01', 'C434137', 2, 'Signal input option'),
    '551376': ('B32529C0155K189', 'C531128', 2, 'Signal input option'),
    '536171': ('CC0603FRNPO9BN221', 'C519500', 2, 'Alternate for C1842'),
    '50153065': ('224CL0045', 'C47917108', 1, 'Case check'),
}


def read_offer(item):
    url = f'https://item.szlcsc.com/{item}.html'
    response = subprocess.run(['curl', '--silent', '--show-error', '--fail', '--compressed',
        '--max-time', '27', '-w', '\n%{http_code}', url], capture_output=True, check=True)
    body, _, http = response.stdout.rpartition(b'\n')
    if http != b'200':
        raise RuntimeError('Public listing unavailable. Keep the last receipt.')
    page = PublicItem()
    page.feed(body.decode())
    data = json.loads(''.join(page.fragments))['props']['pageProps']
    web = data['webData']
    part = web['productRecord']
    if (part['productModel'],part['productCode']) != ITEMS[item][:2] or str(part['productId']) != item:
        raise ValueError('Product or suffix changed')
    fields = ('productModel','productCode','productName','productGradePlateName','encapsulationModel',
              'productUnit','minBuyNumber','maxBuyNumber','theRatio','convesionRatio',
              'productMinEncapsulationNumber','productUnsealVendition','isShowPrice','encaptionPrice',
              'hasStockNow','productPriceList')
    link = (web.get('pdfFileDetailVO') or {}).get('fileUrl')
    return dict(url=url, as_of_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'),
        generated=data['pageGeneratedAt'], sha256=sha256(body).hexdigest(),
        product={k:part.get(k) for k in fields}, Guangdong=web['gdWarehouseStockNumber'],
        Jiangsu=web['jsWarehouseStockNumber'], total=web['totalStockNumber'],
        page_price_CNY=data['price'] if part.get('isShowPrice') else None,
        maker_sheet='https://atta.szlcsc.com'+link if link else None)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--refresh',action='store_true',required=True)
    p.parse_args()
    offers = []
    for key in ITEMS:
        if offers:
            time.sleep(1.5)
        row = read_offer(key)
        print(key, ITEMS[key][0], row['total'], row['page_price_CNY'], flush=True)
        offers.append(row)
    out = dict(supplier='深圳市立创电子商务有限公司', offers=offers, payment_confirmed=False,
               Shanghai_confirmed=False, order=False, quote=False)
    (D/'offers.json').write_text(json.dumps(out, indent=1, ensure_ascii=False, allow_nan=False)+'\n')
