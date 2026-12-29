"""Read only named public Chinese listings for the added control positions."""
from pathlib import Path
import json
import sys
import time
from offers import fetch

OUT=Path(__file__).resolve().parent/'evidence/logic_offers.json'
ITEMS={'20435':'BAT54SLT1G','921406':'RT0603BRD07102KL','373968':'PTFR0603B5K10N9',
       '2806278':'PTFR0603B6K80N9','2806312':'PTFR0603B43K2N9'}


def sample():
    rows=[]
    for code,name in ITEMS.items():
        if rows:time.sleep(1.5)
        rows.append(fetch(code,name))
    return dict(rows=rows,order=False,quotation=False,payment=False,Shanghai=False)


if __name__=='__main__':
    if OUT.exists() or sys.argv[1:]!=['--sample']:
        raise SystemExit('One public sample only. Keep the saved reading.')
    OUT.write_text(json.dumps(sample(),indent=1,ensure_ascii=False)+'\n')
