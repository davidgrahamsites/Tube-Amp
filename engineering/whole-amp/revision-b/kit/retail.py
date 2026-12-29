"""Compute a traceable partial basket. Leave unquoted, out-of-stock and delivery costs open."""
from collections import Counter, defaultdict
from decimal import Decimal as D
from urllib.parse import quote
from inventory import read
from records import archived, other_sources, code_ok

FRESH = "Mainland tier"
PAST = "Historic estimate"


def retail_count(need, minimum, step):
    if type(need) is not int or need < 1:
        raise ValueError("Enter a positive number of pieces")
    if type(minimum) is not int or minimum < 1:
        return None
    if need <= minimum:
        return minimum
    if type(step) is not int or step < 1:
        return None
    return minimum + ((need-minimum+step-1)//step)*step


def tier(offer, packs):
    if not offer["retail_price_visible"] or offer["guide"] or offer["promotion"]:
        return None
    rows = [t for t in offer["tiers"] if t["startPurchasedNumber"] <= packs
            and (t["endPurchasedNumber"] == -1 or packs <= t["endPurchasedNumber"])]
    if len(rows) != 1:
        return None
    row = rows[0]
    if row["isPriceLess"] or row["productPrice"] != row["thePrice"]:
        return None
    price = D(str(row["thePrice"]))
    if price <= 0 or not price.is_finite():
        return None
    pack = row.get("minEncapsulationUnitPrice")
    if pack is not None:
        if abs(price*offer["factory_pack"]-D(str(pack))) > D(".011"):
            return None
    return price


def new_offer(row, record):
    part = record["offers"][0]
    assert part["mpn"] == record["query"] == row["mpn"] and code_ok(part["code"])
    row.update(code=part["code"], url=part["url"], observed=record["retrieved_utc"][:10],
               maker=part["maker"], package=part["package"], stock=part["stock"],
               smt_display_pcs=part["smt_listing"], evidence="evidence/one-mainland.json",
               retail_state="Check domestic loose stock and packaging")
    if part["gd"] is None or part["js"] is None:
        return
    step = part["step"]
    if not step or step != part["conversion"] or part["unit"] != "个":
        return
    moq = part["minimum_sales"]*step
    buy = retail_count(row["fit"], moq, step)
    packs = buy//step
    stock = part["gd"]+part["js"]
    row.update(minimum=moq, step=step, retail_pcs=buy, extra=buy-row["fit"], stock=stock)
    if part["maximum_sales"] not in (-1,None) and packs > part["maximum_sales"]:
        row["retail_state"] = "Exceeds sales limit"
        return
    if stock < buy or stock != part["stock"]:
        row["retail_state"] = "No confirmed stock for pack"
        return
    price = tier(part,packs)
    if price is None:
        row["retail_state"] = "Check tier"
        return
    row.update(unit_cny=str(price), estimate_cny=str(price*buy), retail_state=FRESH,
               price_source="evidence/one-mainland.json", price_date=record["retrieved_utc"][:10])


def older_offer(row, all_offers):
    offers = sorted(all_offers,key=lambda x:x["date"], reverse=True)
    numbers = {o["code"] for o in offers if code_ok(o["code"])}
    if len(numbers)>1:
        row["retail_state"]="Compare multiple listed codes"
        return
    pool = [o for o in offers if not numbers or o["code"] in numbers]
    if not pool:
        return
    base = next((v for v in pool if v["moq"] and v["step"] and v["stock"] is not None), pool[0])
    unit = next((v for v in pool if v["old_cny"] and v["code"]==base["code"]), None)
    name = next((v for v in pool if v["package"] and v["maker"] and v["code"]==base["code"]), base)
    minimum = base["moq"] or (unit["moq"] if unit else None)
    qty = retail_count(row["fit"], minimum, base["step"])
    stock = base["stock"]
    row.update(code=base["code"] if numbers else "", url=base["url"], stock=stock, observed=base["date"],
               evidence=base["source"], maker=name["maker"], package=name["package"],
               identity_source=name["source"], minimum=minimum, step=base["step"],
               retail_pcs=qty, extra=qty-row["fit"] if qty else None,
               starting_cny=base["from_cny"], retail_state="Price or pack check")
    if not qty or not unit or not unit["date"] or not base["date"]:
        return
    if type(stock) is not int or stock<qty or unit["moq"]!=minimum:
        row["retail_state"]="Stock or minimum check"
        return
    price = D(str(unit["old_cny"]))
    if not price.is_finite() or price<=0:
        return
    row.update(unit_cny=str(price), estimate_cny=str(price*qty),
               price_source=unit["source"], price_date=unit["date"], retail_state=PAST)


def leads(row, records, checks):
    mpn=row["mpn"]
    if mpn in checks:
        n = checks[mpn]
        if row["code"] and n["code"]!=row["code"]:
            return
        if not row["code"]:
            row.update(code=n["code"], url=n["url"], maker=n["maker"], package=n["package"],
                       identity_source="evidence/one-sources.json",
                       search_state="Indexed mainland match. Verify stock and order step.")
    if mpn not in records:
        return
    ref=records[mpn]
    row["alternate"]=ref["url"]
    row["other_listed_pcs"]=ref["listed_stock"]
    if row["estimate_cny"] is None and ref["from_one_cny"] and 0<row["fit"]<=min(ref["rate_ceiling_pcs"],ref["listed_stock"]):
        row["other_unit_cny"]=ref["from_one_cny"]
        row["other_estimate_cny"]=str(D(ref["from_one_cny"])*row["fit"])


def price(parts):
    fit = Counter()
    roles = defaultdict(list)
    for item in parts:
        fit[item["mpn"]] += item["count"]
        roles[item["mpn"]].append(item["owner"]+" "+item["ref"]+" x"+str(item["count"]))
    history = [item for item in archived() if item["mpn"] in fit]
    links = other_sources()
    links.update({"08055A152FAT2A":"https://www.newark.com/kyocera-avx/08055a152fat2a/cap-1500pf-50v-mlcc-0805/dp/96Y8489",
                  "08055A821FAT2A":"https://www.newark.com/kyocera-avx/08055a821fat2a/cap-mlcc-c0g-820pf-50v-0805/dp/96Y8509"})
    listings = read("one-mainland")
    searches = {r["query"]:r for r in listings["records"]}
    assert len(searches) == len(listings["records"])
    more=read("one-sources")
    supplemental={x["mpn"]:x for x in more["other"]}
    checks={x["mpn"]:x for x in more["mainland"]}
    assert len(supplemental)==len(more["other"])
    assert set(supplemental)<=set(fit) and set(checks)<=set(fit)
    ledger = []
    for mpn, count in sorted(fit.items()):
        record = searches.get(mpn)
        history_rows = [o for o in history if o["mpn"]==mpn]
        search = "https://so.szlcsc.com/global.html?k="+quote(mpn,safe="")
        result = "Review existing records" if history_rows else "Public verification open"
        if record:
            result = str(len(record["offers"]))+" exact page matches"
        row = dict(mpn=mpn, fit=count, retail_pcs=None, extra=None, minimum=None, step=None,
                   code="", maker="", package="", stock=None, observed="", url="", evidence="",
                   identity_source="", starting_cny=None, unit_cny=None, estimate_cny=None,
                   price_date="", price_source="", retail_state="Open", mainland_search=search,
                   search_state=result, alternate=links.get(mpn,""), smt_display_pcs=None,
                   assembly_qualified=False, approved=0, uses=" | ".join(roles[mpn]))
        if record and len(record["offers"])==1:
            new_offer(row, record)
        elif not record:
            older_offer(row, history_rows)
        row.update(other_listed_pcs=None,other_unit_cny=None,other_estimate_cny=None)
        leads(row,supplemental,checks)
        ledger.append(row)
    return ledger, history


def totals(ledger):
    summary = {}
    for kind in (FRESH,PAST):
        rows = [r for r in ledger if r["retail_state"] == kind]
        summary[kind] = dict(lines=len(rows), fit=sum(q["fit"] for q in rows),
            pack=sum(q["retail_pcs"] for q in rows), excess=sum(q["extra"] for q in rows),
            merchandise_cny=str(sum(D(q["estimate_cny"]) for q in rows)))
    support=[r for r in ledger if r["other_estimate_cny"]]
    assert all(r["estimate_cny"] is None for r in support)
    summary["Other indexed leads"]=dict(lines=len(support),fit=sum(q["fit"] for q in support),
                     merchandise_cny=str(sum(D(x["other_estimate_cny"]) for x in support)))
    return summary
