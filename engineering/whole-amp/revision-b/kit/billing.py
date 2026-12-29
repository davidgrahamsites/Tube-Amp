"""Evaluate a separate, filled quote worksheet in CNY. A calculated price grants no release."""
from decimal import Decimal as D, ROUND_HALF_UP
import csv
import datetime
from pathlib import Path
import sys

import china_terms
from inventory import E
from retail import retail_count

COSTS = ("board_test_and_minimums","assembly_and_tooling","other_materials","freight",
         "tax_not_included","correction_allowance","extra_fixtures")
FIELDS = ("supply","quote_id","valid_until","minimum","step","quoted_pcs","unit_cny",
          "available_pcs","identity_checked","package_checked")


def sheet(ledger, gaps):
    def line(name, reference, count):
        return dict(item=name, reference=reference, required=count,
                    **{key:"" for key in FIELDS+china_terms.FIELDS})
    items = [line("part",r["mpn"],r["fit"]) for r in ledger]
    items += [line("scope",r["group"],1) for r in gaps]
    items += [line("charge",key,1) for key in COSTS]
    return items


def quote(rows, template, today):
    base = {(r["item"],r["reference"]):int(r["required"]) for r in template}
    included, errors, seen = {}, [], set()
    assert len(base)==len(template)
    for row in rows:
        key = row["item"],row["reference"]
        if key in seen or key not in base:
            raise ValueError("Unexpected or repeated line "+str(key))
        seen.add(key)
        if int(row["required"])!=base[key]:
            raise ValueError("Quantity changed "+str(key))
        if any(not (row.get(k) or "").strip() for k in FIELDS):
            errors.append([*key, "Missing fields"])
            continue
        if any(row[k].strip().lower()!="yes" for k in ("identity_checked","package_checked")):
            errors.append([*key,"Check part, scope, approvals and packaging"])
            continue
        if datetime.date.fromisoformat(row["valid_until"]) < today:
            errors.append([*key, "Quote expired"])
            continue
        minimum, step, count, stock = (int(row[k]) for k in ("minimum","step","quoted_pcs","available_pcs"))
        rate = D(row["unit_cny"])
        if not rate.is_finite() or rate<0 or min(step,minimum)<1:
            raise ValueError("Invalid price or sale unit "+str(key))
        if rate==0 and not row["quote_id"].startswith("included/"):
            errors.append([*key,"Document inclusion, waived charge or stock credit"])
            continue
        issue = china_terms.missing(row, rate)
        if issue:
            errors.append([*key,issue])
            continue
        if count!=retail_count(base[key], minimum, step) or count>stock:
            errors.append([*key, "Fix pack, minimum or available quantity"])
            continue
        if key[0]!="part" and (count,step,minimum)!=(1,1,1):
            raise ValueError("Use one nonoverlapping bundle or charge "+str(key))
        included[key]=count*rate
    if seen!=set(base):
        raise ValueError("Missing quote rows")
    def money(value):
        return str(value.quantize(D(".01"),rounding=ROUND_HALF_UP))
    subtotal=sum(included.values(), D(0))
    complete=not errors and len(included)==len(base)
    correction=included.get(("charge","correction_allowance"))
    return dict(covered=len(included), lines=len(base), issues=errors, partial_cny=money(subtotal),
                before_correction_cny=money(subtotal-correction) if complete else None,
                with_correction_cny=money(subtotal) if complete else None,
                purchase_approved=False, fabrication_approved=False)


def form(path):
    with path.open(encoding="utf-8-sig",newline="") as stream:
        return list(csv.DictReader(stream))


if __name__=="__main__":
    import json
    template = form(E/"one-quote-template.csv")
    result = quote(form(Path(sys.argv[1])),template,datetime.date.today())
    print(json.dumps(result, indent=2, ensure_ascii=False))
