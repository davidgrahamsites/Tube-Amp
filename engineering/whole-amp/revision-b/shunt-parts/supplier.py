"""Read the named public product pages only. Retain typed offer fields and a digest."""
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import time


DEST = Path(__file__).parent / 'evidence' / 'mainland.json'
ITEMS = {
    '57402865': ('PCSR2512BR100N6', 'C54161996'),
    '57402866': ('PCSR2512DR100N6', 'C54161997'),
    '1446975': ('Y44870R10000B9W', 'C1356688'),
}


class PublicItem(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.fragments = []

    def handle_starttag(self, tag, attrs):
        self.active = tag == 'script' and dict(attrs).get('id') == '__NEXT_DATA__'

    def handle_endtag(self, tag):
        if tag == 'script':
            self.active = False

    def handle_data(self, data):
        if self.active:
            self.fragments.append(data)


def read_offer(item):
    url = f'https://item.szlcsc.com/{item}.html'
    response = subprocess.run(['curl', '--silent', '--show-error', '--fail', '--compressed',
        '--max-time', '22', '-w', '\n%{http_code}', url], capture_output=True, check=True)
    body, _, http = response.stdout.rpartition(b'\n')
    if http != b'200':
        raise RuntimeError('Public item unavailable. Keep the last receipt.')
    page = PublicItem()
    page.feed(body.decode())
    data = json.loads(''.join(page.fragments))['props']['pageProps']
    web = data['webData']
    part = web['productRecord']
    if (part['productModel'],part['productCode']) != ITEMS[item] or str(part['productId']) != item:
        raise ValueError('Product or suffix changed')
    fields = ('productModel', 'productCode', 'productName', 'productGradePlateName',
              'encapsulationModel', 'productUnit', 'minBuyNumber', 'theRatio',
              'convesionRatio', 'productMinEncapsulationNumber', 'productUnsealVendition',
              'isShowPrice', 'encaptionPrice', 'hasStockNow')
    return dict(url=url, as_of_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'),
        generated=data['pageGeneratedAt'], sha256=sha256(body).hexdigest(), size_bytes=len(body),
        product={k:part[k] for k in fields}, Guangdong=web['gdWarehouseStockNumber'],
        Jiangsu=web['jsWarehouseStockNumber'], total=web['totalStockNumber'],
        page_price_CNY=data['price'] if part['isShowPrice'] else None,
        maker_sheet='https://atta.szlcsc.com'+web['pdfFileDetailVO']['fileUrl'])


if __name__ == '__main__':
    offers = []
    for item in ITEMS:
        if offers:
            time.sleep(1.5)
        offers.append(read_offer(item))
    receipt = dict(supplier='深圳市立创电子商务有限公司', offers=offers,
        one_piece_price_confirmed=False, payment_confirmed=False, Shanghai_confirmed=False,
        order=False, quote=False)
    DEST.write_text(json.dumps(receipt, indent=2, ensure_ascii=False, allow_nan=False)+'\n')
