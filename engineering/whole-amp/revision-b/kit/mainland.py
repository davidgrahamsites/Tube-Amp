"""Read public mainland retail listings. Query one component number at a time. Never submit a BOM."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import quote


def parse(body, part):
    node = re.search(rb'<script[^>]+id="__NEXT_DATA__"[^>]*>(.+?)</script>', body, re.S)
    if not node:
        raise ValueError("No public listing data")
    page = json.loads(node[1])
    data = page["props"]["pageProps"]
    products = data["soData"]["searchResult"]["productRecordList"]
    offers = []
    for row in products or []:
        p = row.get("productVO") or {}
        if p.get("productModel") != part:
            continue
        code = p["productCode"]
        item = str(p["productId"])
        if not re.fullmatch(r"C\d+", code) or not item.isdecimal():
            continue
        tiers = [{k: v.get(k) for k in ("startPurchasedNumber", "endPurchasedNumber",
                 "productPrice", "thePrice", "minEncapsulationUnitPrice", "isPriceLess")}
                 for v in p.get("productPriceList") or []]
        offers.append(dict(mpn=p["productModel"], code=code,
             url="https://item.szlcsc.com/"+item+".html",
             maker=p.get("productGradePlateName"), package=p.get("encapsulationModel"),
             title=p.get("productName"), unit=p.get("productUnit"),
             step=p.get("theRatio"), conversion=p.get("convesionRatio"),
             minimum_sales=p.get("minBuyNumber"), maximum_sales=p.get("maxBuyNumber"),
             factory_pack=p.get("productMinEncapsulationNumber"),
             gd=row.get("gdWarehouseStockNumber"), js=row.get("jsWarehouseStockNumber"),
             stock=row.get("totalStockNumber"), retail_price_visible=p.get("isShowPrice"),
             smt_listing=row.get("smtStockNumber"), tiers=tiers,
             promotion=bool(row.get("isPromotionDiscount") or p.get("isPromotionDiscount")),
             guide=bool(row.get("isGuidePrice"))))
    return dict(offers=offers, result_count_on_page=len(products or []))


def observe(part):
    url = "https://so.szlcsc.com/global.html?k="+quote(part, safe="")
    run = subprocess.run(["curl", "--silent", "--show-error", "--compressed",
                          "--max-time", "22", "-w", "\n%{http_code}", url], capture_output=True)
    body, _, status = run.stdout.rpartition(b"\n")
    meta = dict(query=part, url=url, retrieved_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                http=status.decode(errors="replace"), sha256=sha256(body).hexdigest(), bytes=len(body))
    if status == b"200" and run.returncode == 0:
        try:
            return dict(**meta, **parse(body, part))
        except (KeyError, TypeError, ValueError) as err:
            return dict(**meta, error=type(err).__name__+": "+str(err)[:80])
    return dict(**meta, error="No usable public response")


def capture(numbers, destination):
    destination.mkdir(exist_ok=True)
    for i, part in enumerate(numbers, 1):
        assert part and len(part) < 70 and "\n" not in part
        file = destination/(sha256(part.encode()).hexdigest()+".json")
        if file.exists():
            existing = json.loads(file.read_text())
            assert existing["query"] == part
            if existing.get("http") != "200":
                raise RuntimeError("Resolve the saved catalog interruption first")
            continue
        item = observe(part)
        print(i, part, item["http"], item.get("error", len(item.get("offers", []))), flush=True)
        if item["http"] in ("301", "302", "303", "307", "308", "401", "403", "429"):
            raise RuntimeError("Store declined further reads")
        file.write_text(json.dumps(item, ensure_ascii=False, allow_nan=False)+"\n")
        time.sleep(1.4)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("numbers", type=Path)
    parser.add_argument("scratch", type=Path)
    args = parser.parse_args()
    capture(sorted(set(json.loads(args.numbers.read_text()))), args.scratch)
