"""Reuse the public item reader. No account, order, login or supplier contact."""
import json
from pathlib import Path
import sys
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'transition-fix'))
from market import fetch

ITEMS={'156752':'UF5404-E3/54','167674':'ES3D-13-F','14002':'SS34-E3/57T','84693':'1N4148W-7-F','3073059':'TLV6700DDCR',
       '86219':'2N7002K-7','106793':'RC0603FR-071ML','115859':'RC0603FR-072ML',
       '2465243':'C0402C391F5GACTU','173481':'GRM1555C1H391FA01D',
       '921656':'RT0603BRD07316RL','742274':'RT0603BRD07274RL',
       '921603':'RT0603BRD07267RL','1955123':'C0805C391FCGACAUTO',
       '762604':'AQY212GS','762428':'AQY221N2SX'}
OUT=HERE/'evidence/offers.json'

if __name__=='__main__':
    if sys.argv[1:]!=['--sample']:
        raise SystemExit('Use --sample only for a public price check')
    rows=json.loads(OUT.read_text())['rows'] if OUT.exists() else []
    for key,model in ITEMS.items():
        if any(r['model']==model for r in rows):continue
        if rows:time.sleep(1.6)
        row=fetch(key,model)
        rows.append(row)
        print(key,model,row['record']['productCode'],row['total'],row['display_CNY'],flush=True)
    OUT.write_text(json.dumps(dict(rows=rows,quotation=False,payment=False,Shanghai=False,order=False,
        hardware_verified=False,release=False),indent=1,ensure_ascii=False)+'\n')
