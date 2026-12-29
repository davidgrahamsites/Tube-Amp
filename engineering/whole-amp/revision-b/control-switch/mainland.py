"""Read only the additional mainland listings. Do not assume stock or checkout."""
import json
from pathlib import Path
import argparse
import sys
from unittest.mock import patch

D=Path(__file__).resolve().parent
FILE=D/'parts.json'
ITEMS={'107979':('MMBFJ177LT1G','C106763',5,'Normally-on shunt'),
       '45228337':('TLV1814PWR','C43134047',1,'Control comparator'),
       '143235':('LM4040BIM3-2.5/NOPB','C131939',1,'Shared reference'),
       '112001':('RT0603BRD071KL','C110776',5,'Limit shunt current'),
       '78187':('GRM2165C1H222JA01D','C77060',3,'Control pin capacitance'),
       '921503':('RT0603BRD07178KL','C861165',4,'Gate pull and SDZ sense')}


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
