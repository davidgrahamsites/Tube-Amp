"""One public China listing for the 5.10 kΩ RT alternative. Never contact a seller or open checkout."""
import argparse
import json
import sys
from pathlib import Path
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
CATALOG={"124239":("RT0603BRD075K1L","C122969",1,"R10 or R13 candidate")}
OUT=HERE/"alternate.json"


def get():
    sys.path.insert(0,str(HERE.parent/"bridge-support"))
    import offers
    with patch.object(offers,"ITEMS",CATALOG):
        source=offers.read_offer("124239")
    fields=("url","as_of_utc","generated","sha256","page_price_CNY","maker_sheet")
    names=("productModel","productName","productCode","encapsulationModel","minBuyNumber","theRatio")
    return {**{k:source[k] for k in fields},"product":{k:source["product"][k] for k in names}}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--refresh",action="store_true")
    if p.parse_args().refresh:
        OUT.write_text(json.dumps(get(),ensure_ascii=False,indent=2)+"\n")
    record=json.loads(OUT.read_text())
    assert tuple(record["product"][k] for k in ["productModel","productCode"])==CATALOG["124239"][:2]
    assert record["url"]=="https://item.szlcsc.com/124239.html"
    print(record["product"]["productCode"],record["as_of_utc"])
