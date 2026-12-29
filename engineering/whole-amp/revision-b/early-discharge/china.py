"""Save only the named public mainland product records. No account, order or checkout."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(1,str(D.parent/'transition-fix'))
from market import fetch

PARTS={'1471334':'FMP100FTE52-681K','113245':'MFR0S2F6803A20','754413':'MF1/2W-680KΩ±1%T52','528550':'MF0207FTE52-470K','1471681':'FMP200FBE52-1M','1889845':'MFP200BRE52-1M','184317':'MFR1WSFTE52-1M','1464100':'MF0207FTE52-1M','742979':'RV1206FR-071ML','186921':'HR2512F1M00E04Z','2570948':'HVCB2512FKC1M00'}

if __name__=='__main__':
    if sys.argv[1:]!=['--sample']:raise SystemExit('Explicit --sample required')
    p=D/'china.json'
    rows=json.loads(p.read_bytes())['rows'] if p.exists() else []
    for code,name in PARTS.items():
        if not any(r['model']==name for r in rows):
            row=fetch(code,name)
            rows.append(row)
            print(name,row['record']['productCode'],row['display_CNY'],row['total'],flush=True)
            p.write_text(json.dumps(dict(rows=rows,quote=False,order=False,payment=False,Shanghai=False),
                                   indent=1,ensure_ascii=False)+'\n')
