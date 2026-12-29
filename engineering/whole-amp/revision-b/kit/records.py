"""Read exact-number observations from the project. Do not infer an order price from a starting price."""
import csv
import json
import re

from additions import CURRENT, ROOT

COMP = CURRENT.parent
WHOLE = ROOT.parent
SOURCE = ROOT.parents[1]
FILES = """retail-packs ten-megohm-shunts switch-harness-parts reservoir-replica-parts
wet-clamps spring-tank-header-parts return-bridge-sample-parts r220k-evidence 1608a-bench-parts
input-clamp-parts preamp-small-capacitors wet-clamp-sample-offer reverb-supply-header-parts
aux-rectifier-parts loop-buffer-parts panel-board-connectors spring-drive-capacitor
return-gain-fixture-parts mains-main-transformer-offer pedal-harness-parts aux-bank-connector-parts
power-selection-evidence passive-return-trial-parts power-control-semiconductor-parts
preamp-resistor-additions buy-list-stock r616-mainland buffer-bypass-parts c214-evidence
mains-entry-offers mains-aux-supply-offers""".split()


def json_rows(path):
    return json.loads(path.read_text())


def dictionaries(seed):
    if isinstance(seed, dict):
        yield seed
        for obj in seed.values():
            yield from dictionaries(obj)
    elif isinstance(seed, list):
        for obj in seed:
            yield from dictionaries(obj)


def places(a,b):
    if type(a) is int and type(b) is int:
        return a+b


def code_ok(s):
    return bool(re.fullmatch(r"C[0-9]+",s or ""))


def first(x, *keys):
    return next((x[k] for k in keys if x.get(k) not in (None, "")), None)


def archived():
    # A named code is one listing. Never transfer a price to another code.
    rows = []
    def note(file, mpn, date, code, url, minimum=None, step=None, stock=None,
             starting=None, earlier=None, package=None, maker=None, source_kind="catalog"):
        if not mpn or not isinstance(url,str) or not url.startswith(("https://","http://")):
            return
        if not code_ok(code) and source_kind!="other":
            return
        rows.append(dict(mpn=mpn, date=str(date or "")[:10], code=code, url=url,
                         moq=minimum, step=step, stock=stock, from_cny=starting,
                         old_cny=earlier, package=package, maker=maker,
                         kind=source_kind, source="../../"+str(file.relative_to(SOURCE))))

    f = COMP/"candidate-register.json"
    for r in json_rows(f):
        code = r.get("supplier_sku")
        note(f, r["mpn"], r.get("observed"), code, r.get("supplier_url"),
             r.get("minimum_quantity"), None, r.get("observed_domestic_stock"),
             earlier=r.get("unit_price_cny"), source_kind="register" if code_ok(code) else "other")
    f = COMP/"evidence"/"selected-mainland-listings.json"
    for r in json_rows(f)["rows"]:
        note(f, r["mpn"], r.get("page_generated_utc"), r["code"], r["url"],
             stock=places(r.get("guangdong_pcs"),r.get("jiangsu_pcs")),
             starting=r.get("catalog_cny_tier_unspecified"), package=r.get("package"), maker=r.get("maker"))
    f = COMP/"evidence"/"mainland-parts.json"
    for r in json_rows(f)["parts"]:
        step = r.get("standard_purchase_increment_pieces")
        moq = step*r["raw_min_buy_number"] if step and r.get("raw_min_buy_number") else None
        note(f, r["part_number"], r.get("page_generated_utc"), r.get("szlcsc_code"), r.get("source"),
             moq, step, places(r.get("guangdong_retail_pieces"),r.get("jiangsu_retail_pieces")),
             starting=r.get("reference_starting_cny_per_piece"), package=r.get("package"), maker=r.get("manufacturer"))
    f = COMP/"harness-hardware-candidates.json"
    info = json_rows(f)
    for r in info["parts"]:
        note(f, r["mpn"], info.get("observed"), r.get("sku"), r.get("url"),
             r.get("MOQ"), stock=r.get("stock"), earlier=r.get("unit_CNY"))
    f = WHOLE/"control-switching"/"supplier-observations.json"
    for r in dictionaries(json_rows(f)):
        note(f, r.get("mpn"), r.get("observed_on"), r.get("lcsc_code"), r.get("url"),
             r.get("minimum_quantity"), stock=r.get("retail_stock"),
             earlier=r.get("rmb_each_at_minimum"), maker=r.get("manufacturer"))
    f = WHOLE/"expression-control"/"results"/"jack-domestic-source-observation.json"
    a = json_rows(f)
    r = a["fields"]
    note(f,r["productModel"],a["observed_on"],a["lcsc_code"],a["url"],
         r["minBuyNumber"]*r["theRatio"],r["theRatio"],r["stockNumber"],
         package=r["encapsulationModel"],maker=r["productGradePlateName"])
    for stem in FILES:
        f = CURRENT/(stem+".json")
        data = json_rows(f)
        for r in dictionaries(data):
            if not isinstance(r.get("mpn"),str):
                continue
            note(f, r["mpn"], first(r,"retrieved_utc","observed_on","source_generated_utc",
                 "page_generated_utc","checked_on") or first(data,"checked_utc","checked_on","observed_on"),
                 first(r,"code","sku","lcsc_code"), first(r,"catalog_url","source_url","url"),
                 r.get("minimum_pcs"), first(r,"order_step_pcs","increment_pcs"),
                 places(r.get("guangdong_loose_pcs"),r.get("jiangsu_loose_pcs")),
                 starting=first(r,"starting_unit_price_cny","starting_cny","starting_price_cny"),
                 package=r.get("package"),maker=r.get("manufacturer"))
    return rows


def other_sources():
    # Retain alternate suppliers separately. Never use quantities from an earlier design.
    links = {}
    with (CURRENT/"buy-list.csv").open(encoding="utf-8-sig") as inp:
        for x in csv.DictReader(inp):
            url = next((s for s in [x["url"],x["alternate_url"]] if s.startswith("https://")
                        and ".szlcsc.com/" not in s), None)
            if not url:
                continue
            part = x["part"]
            for prefix in ("Hammond ", "Triad Magnetics ", "MEAN WELL ", "Alpha ", "Belton ", "Cliff "):
                part = part.removeprefix(prefix)
            part = part.split(", ")[0]
            links[part] = url
    with (CURRENT/"current-purchase.csv").open(encoding="utf-8-sig") as inp:
        for x in csv.DictReader(inp):
            if x["supplier_route"].startswith("https://") and ".szlcsc.com/" not in x["supplier_route"]:
                links[x["current_part"]] = x["supplier_route"]
    return links
