"""Read only the two additional mainland listings. Do not assume stock or checkout."""
import json
from pathlib import Path
import argparse
import sys
from unittest.mock import patch

D=Path(__file__).resolve().parent
FILE=D/'parts.json'
ITEMS={'775898':('RT0603BRD0716K2L','C728583',2,'R8 and R11'),
       '293269':('RT0603BRD073K3L','C309653',3,'R12, R15, R16')}


def update():
    sys.path.insert(1,str(D.parent/'control-recovery'))
    import parts
    with patch.object(parts,'ITEMS',ITEMS):
        values=parts.refresh()
    FILE.write_text(json.dumps(values,ensure_ascii=False,indent=1)+'\n')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--refresh',action='store_true')
    if ap.parse_args().refresh:update()
    for num,row in zip(ITEMS,json.loads(FILE.read_text())['items'],strict=True):
        x=row['product']
        assert (x['productModel'],x['productCode'])==ITEMS[num][:2]
        print(x['productModel'],x['theRatio'],row['page_price_CNY'])
