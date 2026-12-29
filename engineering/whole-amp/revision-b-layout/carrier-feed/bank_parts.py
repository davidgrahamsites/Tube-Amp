"""Read public listings for the lower-loss feed choices. Never submit an order."""
import json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
W=HERE.parents[1]
sys.path.insert(0,str(W/'revision-b/transition-fix'))
from market import fetch
LIST={'396920':'EEUFR1E331','446818':'UPW1E331MPD','1672105':'UPM1E331MPD6','246614':'UHV1E331MPD','1731642':'25ZL330MEFC8X16','396924':'EEUFR1E471L','190059':'EEUFC1E221','562750':'EEUFR1V271L','5689269':'25YXS330MEFC8X11.5','1588566':'25PX330MEFC8X11.5','240893':'25ME330WG','177061':'NXK 25V330 8*11.5','44351363':'LKMD1151E331MF','1685892':'UPA1E331MPD','60451':'KM331M025F115A'}
TABLE=HERE/'evidence/bank.json'


def run(check):
    import time
    doc=json.loads(TABLE.read_text())if TABLE.exists()else dict(rows=[],order=False,quote=False,Shanghai_delivery=False,payment_confirmed=False)
    assert not any(doc[k] for k in ('order','quote','Shanghai_delivery','payment_confirmed'))
    existing={r['model']:r for r in doc['rows']}
    assert len(existing)==len(doc['rows'])
    for key,model in LIST.items():
        if model not in existing and not check:
            try:
                if doc["rows"]:time.sleep(1.5)
                row=fetch(key,model)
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
