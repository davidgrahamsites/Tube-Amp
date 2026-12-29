"""Collect only the two additional public mainland listings when explicitly selected."""
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parent
DEST=ROOT/"evidence"/"e96-parts.json"
TARGETS={"149052":"RC0603FR-0738K3L","923778":"RT0603FRE07267RL","23651":"0603WAF2670T5E",
         "922334":"RT0603BRE0766R5L", "8246565":"RE0603FRE0766R5L", "49306100":"PTFR0603B66R5N9"}


def fetch():
    sys.path.insert(0,str(ROOT.parents[2]/"revision-b/transition-fix"))
    import market
    records=json.loads(DEST.read_text())["rows"] if DEST.exists() else []
    for key,mpn in TARGETS.items():
        if any(r["model"]==mpn for r in records):
            continue
        data=market.fetch(key,mpn)
        print(mpn,data["record"],data["total"],data["sheet"],flush=True)
        records.append(data)
    DEST.write_text(json.dumps(dict(rows=records,quote=False,order=False,payment=False),indent=1,
                               ensure_ascii=False)+"\n")


def receipts():
    result=json.loads(DEST.read_bytes())
    assert not any(result[k] for k in ("order","quote","payment"))
    rows={i["model"]:i for i in result["rows"]}
    assert len(rows)==len(TARGETS)
    for key,mpn in TARGETS.items():
        item=rows[mpn]
        assert item["record"]["productModel"]==mpn
        assert item["record"]["encapsulationModel"]=="0603"
        assert item["page"]==f"https://item.szlcsc.com/{key}.html"
    return rows


if __name__=="__main__":
    if sys.argv[1:]==["--sample"]:
        fetch()
    for model,row in receipts().items():
        print(model,row["record"]["productCode"],row["total"])
