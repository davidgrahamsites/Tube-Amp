"""Read mainland parts for C4 through C9. Keep piece counts separate from installed capacitance."""
import json
from pathlib import Path
from unittest.mock import patch
import sys
import time
import resistors as r

FILE=r.HERE/'timing-parts.json'
ITEMS={
 '49558243':('0805CG102F500NT','C47345134',1,'C4'),
 '18723068':('GCM2165C1H181FA16D','C17593832',1,'C5'),
 '4436013':('MA0805CG181F500','C3867519',1,'C5'),
 '4408214':('CC0805FRNPOABN181','C3839731',1,'C5'),
 '177117':('0603CG180F500NT','C165734',1,'C6'),
 '137831':('GCM1885C1H180FA16D','C126551',1,'C6'),
 '108337':('CC0805JRNPO9BN681','C107121',1,'C7'),
 '4477170':('CBR08C560F5GAC','C3908638',1,'C8'),
 '53406446':('TCC0603COG470F500CT','C50767271',1,'C9'),
 '4417253':('VJ0603A470FXACW1BC','C3848767',1,'C9'),
 '3044461':('FN21N181J500PAG','C2847438',1,'C5'),
 '55588146':('CGA0805C0G560J500HT','C52711258',1,'C8'),
 '78619':('0805N560J101CT','C77490',1,'C8'),
 '2180':('0805CG560J500NT','C1828',1,'C8'),
 '115062':('CC0805JRNPO9BN181','C113826',1,'C5'),
}


def update():
    data=json.loads(FILE.read_bytes()) if FILE.exists() and '--append' in sys.argv else dict(offers=[],
             order=False,quote=False,payment_confirmed=False,delivery_confirmed=False)
    old={x['product']['productCode']for x in data['offers']}
    with patch.object(r.store,'ITEMS',ITEMS):
        for k,(mpn,code,count,reference)in ITEMS.items():
            if code in old:continue
            v=r.store.read_offer(k)
            a=v['product']
            print(reference,mpn,code,v['total'],a['theRatio'],v['page_price_CNY'],a['productName'],flush=True)
            data['offers'].append(v)
            FILE.write_text(json.dumps(data,allow_nan=False,ensure_ascii=False,indent=1)+'\n')
            time.sleep(1.5)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--append'],['--refresh'])
    update()
