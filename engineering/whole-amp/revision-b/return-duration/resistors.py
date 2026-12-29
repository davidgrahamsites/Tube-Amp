"""Read public mainland listings for the T05 gain and active filter trials."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
import time
import argparse

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'bridge-support'))
import offers as store

ITEMS={
 '1820066':('RN73C1J5K76BTDF','C1729286',1,'R909'),
 '4719854':('RN73H1JTTD1822B10','C4150551',1,'R910'),
 '1953597':('ERA-3VRB2002V','C1862783',1,'R911'),
 '373958':('PTFR0603B20K0N9','C394533',1,'R911'),
 '920554':('RT0603BRB0720KL','C860216',1,'R911'),
 '2806278':('PTFR0603B6K80N9','C2692789',1,'R909 trial'),
 '2806332':('PTFR0603B22K0N9','C2692843',1,'R910 trial'),
 '6886028':('AR03BTBX6191','C5948152',1,'R909 trial'),
 '2180152':('ERA-3ARB622V','C2088561',1,'R909 trial'),
 '56346578':('PTFR0603B5K10V9','C53280145',1,'R909 trial'),
 '2806374':('PTFR0603B11K5N9','C2692885',1,'R910 trial'),
 '2806269':('PTFR0603B9K10N9','C2692780',1,'R909 selected trial'),
 '2806219':('PTFR0603B24K0N9','C2692730',1,'R911 trial'),
 '4653848':('ERA-3ARB822V','C4084573',1,'R909 selected trial'),
 '920875':('RT0603BRB078K2L','C860537',1,'R909 selected trial'),
 '373960':('PTFR0603B10K0N9','C394535',1,'R909 selected trial'),
 '58119':('3296W-1-102LF','C57089',1,'RV901 trial'),
 '61672':('3296W-1-502LF','C60620',1,'RV901 retained'),
 '2806312':('PTFR0603B43K2N9','C2692823',1,'R3 trial'),
 '1811649':('RG1608N-4322-W-T1','C1720869',1,'R3 trial'),
 '1819886':('RN73C1J43K2BTDF','C1729106',1,'R3 trial'),
 '1820102':('RN73C1J5K11BTDF','C1729322',1,'R4 trial'),
 '4880526':('RN73H1JTTD5110A10','C4310083',1,'R4 trial'),
 '4870865':('RN73H1JTTD5491B10','C4300424',1,'R5 trial'),
 '921742':('RT0603BRD0743K2L','C861404',1,'R3 baseline'),
 '742308':('RT0603BRD075K11L','C705788',1,'R4 baseline'),
 '921824':('RT0603BRD075K49L','C861486',1,'R5 baseline'),
 '96405':('RT0603BRD0710KL','C95204',1,'R6 baseline'),
 '56346576':('PTFR0603Q5K10N9','C53280143',1,'R4 trial'),
 '2167672':('RG1608N-512-W-T1','C2076086',1,'R4 trial'),
 '373968':('PTFR0603B5K10N9','C394543',1,'R4 preferred 5.1 kΩ'),
 '1953493':('ERA-3VRB5111V','C1862679',1,'R4 trial'),
}


def refresh():
    rows=[]
    with patch.object(store,'ITEMS',ITEMS):
        for key in ITEMS:
            if rows:
                time.sleep(1.6)
            x=store.read_offer(key)
            d=x['product']
            print(d['productModel'],d['productCode'],d['theRatio'],x['total'],x['page_price_CNY'],flush=True)
            rows.append(x)
    data=dict(offers=rows,order=False,quote=False,delivery_confirmed=False,payment_confirmed=False)
    (HERE/'resistors.json').write_text(json.dumps(data,ensure_ascii=False,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--refresh',action='store_true',required=True)
    ap.parse_args()
    refresh()
