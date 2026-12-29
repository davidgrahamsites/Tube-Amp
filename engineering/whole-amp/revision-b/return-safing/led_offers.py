"""Sample the two additional public Chinese LED-control parts once."""
from pathlib import Path
import json
import sys
import time
from offers import fetch
OUT=Path(__file__).resolve().parent/'evidence/led_offers.json'

if __name__=='__main__':
    if OUT.exists() or sys.argv[1:]!=['--sample']:raise SystemExit('One sample only')
    a=fetch('194735','LM317LIDR')
    time.sleep(1.5)
    b=fetch('775918','RT0603BRE07220RL')
    print([(r['record']['productCode'],r['model'],r['total'],r['display_CNY'],r['record']['theRatio'])for r in (a,b)])
    OUT.write_text(json.dumps(dict(rows=[a,b],order=False,quotation=False,payment=False,Shanghai=False),
                   indent=1,ensure_ascii=False)+'\n')
