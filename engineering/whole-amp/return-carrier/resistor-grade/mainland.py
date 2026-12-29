"""Check named public item pages in mainland China. Store supplier observations only."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
import time

D=Path(__file__).resolve().parent
R=D.parents[1]/'revision-b'
sys.path.insert(1,str(R/'bridge-support'))
import offers as china

NEW={
 '21009875':('PTFR0603Q2K49N9','C19702371',1,'R5 series first'),
 '20998447':('PTFR0603Q3K00V9','C19690953',1,'R5 series second'),
 '21010758':('PTFR0603Q3K00N9','C19703253',1,'R5 series alternate'),
 '2806293':('PTFR0603B5K60N9','C2692804',1,'R5 rejected value'),
 '4716374':('P2TC0603D1002LNTA','C4147072',1,'R6 other footprint'),
 '4609123':('TNPU060310K0AWEN00','C4039908',1,'R6 other footprint'),
 '2806294':('PTFR0603B5K49N9','C2692805',1,'R5, needs larger pads'),
 '49305982':('PTFR0603A10K0N9','C47115530',1,'R6, compare tighter grade'),
 '1801831':('RG1608N-5491-B-T5','C1711058',1,'R5, compare Susumu'),
 '4519328':('ERA-3VRW5491V','C3950769',1,'R5, compare Panasonic'),
 '54484928':('PTFR0603Q10K0N9','C51822132',1,'R6, verify version limits'),
}


def read(keys):
    with patch.object(china,'ITEMS',NEW):
        for i,k in enumerate(keys):
            if i:time.sleep(1.6)
            row=china.read_offer(k)
            print(row['product']['productModel'],row['product']['productCode'],row['total'],
                  row['product']['theRatio'],row['page_price_CNY'],flush=True)
            yield row


def refresh(keys):
    file=D/'offers.json'
    items={s['product']['productCode']:s for s in json.loads(file.read_bytes())['offers']}if file.exists()else {}
    for row in read(keys):items[row['product']['productCode']]=row
    data=dict(offers=list(items.values()),order=False,shipment=False,payment=False,quoted=False)
    file.write_text(json.dumps(data,indent=1,ensure_ascii=False,allow_nan=False)+'\n')


if __name__=='__main__':
    if sys.argv[1:]==['--refresh']:refresh(list(NEW))
    elif sys.argv[1:]:raise SystemExit('Unexpected arguments')
    else:
        rows=json.loads((D/'offers.json').read_bytes())['offers']
        assert {r['product']['productCode']for r in rows}=={q[1]for q in NEW.values()}
        print('Mainland public pages',len(rows))
