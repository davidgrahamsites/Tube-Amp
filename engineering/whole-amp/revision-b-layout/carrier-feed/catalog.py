"""Read public listings for the lower-loss feed choices. Never submit an order."""
import json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
W=HERE.parents[1]
sys.path.insert(0,str(W/'revision-b/transition-fix'))
from market import fetch
LIST={'106804':'RC0603FR-07100RL','3773777':'LM73100RPWR','3069522':'TPS259474LRPWR','109187':'LTC4412ES6#PBF','2745532':'LM74700QDBVTQ1'}
TABLE=HERE/'evidence/china.json'


def run(check):
    doc=json.loads(TABLE.read_text())if TABLE.exists()else dict(rows=[],order=False,quote=False,Shanghai_delivery=False,payment_confirmed=False)
    assert not any(doc[k] for k in ('order','quote','Shanghai_delivery','payment_confirmed'))
    existing={r['model']:r for r in doc['rows']}
    assert len(existing)==len(doc['rows'])
    for key,model in LIST.items():
        if model not in existing and not check:
            try:row=fetch(key,model)
            except Exception as exc:
                print('catalog.py',key,model,type(exc).__name__,flush=True)
                continue
            existing[model]=row
            doc['rows'].append(row)
            TABLE.write_text(json.dumps(doc,ensure_ascii=False,indent=1,sort_keys=True)+'\n')
        assert model in existing
        row=existing[model]
        assert row['record']['productModel']==model and row['page']==f'https://item.szlcsc.com/{key}.html'
        print('catalog.py',model,row['record']['productCode'],row['total'],row['display_CNY'],flush=True)
    assert set(existing)==set(LIST.values())


if __name__=='__main__':run('--check'in sys.argv)
