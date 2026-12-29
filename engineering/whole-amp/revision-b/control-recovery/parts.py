"""Read only the named mainland pages. Preserve compact dated observations."""
from pathlib import Path
import sys
import json
import time
import argparse
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
FILE=HERE/"parts.json"
ITEMS={"921676":("RT0603BRD0734K8L","C861338",2,"Higher shunt trial"),
       "20435":("BAT54SLT1G","C19726",3,"Candidate clamp pair"),
       "48551":("BAT54S,215","C47546",3,"Two rail limits at each input"),
       "921406":("RT0603BRD07102KL","C861068",3,"Upper series trial")}


def refresh():
    sys.path.insert(0,str(HERE.parent/"bridge-support"))
    import offers
    rows=[]
    with patch.object(offers,"ITEMS",ITEMS):
        for ident in ITEMS:
            if rows:time.sleep(1.5)
            item=offers.read_offer(ident)
            for field in ("Guangdong","Jiangsu","total"):item.pop(field)
            for field in ("hasStockNow","productPriceList"):item["product"].pop(field)
            rows.append(item)
    return dict(items=rows,order=False,quote=False,shipment=False,payment=False)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh",action="store_true")
    if ap.parse_args().refresh:
        FILE.write_text(json.dumps(refresh(),ensure_ascii=False,indent=1)+"\n")
    for label,entry in zip(ITEMS,json.loads(FILE.read_text())["items"],strict=True):
        x=entry["product"]
        assert entry["url"]==f"https://item.szlcsc.com/{label}.html"
        assert (x["productModel"],x["productCode"])==ITEMS[label][:2]
        print(x["productModel"],x["theRatio"],entry["page_price_CNY"])
