"""Classify China catalog evidence. A website or search does not establish a quote."""
from collections import Counter
from urllib.parse import quote, urlsplit
import json
from pathlib import Path

from inventory import read


LCSC = "LCSC China"
MABLE = "Mable Audio"
OTHER = "Other China catalog"
SEARCH = "Search only"
VENDORS = {
    "item.szlcsc.com":LCSC, "www.mableaudio.com":MABLE,
    "www.digikey.cn":OTHER, "www.rsonline.cn":OTHER, "www.mouser.cn":OTHER,
    "www.ti.com.cn":OTHER,
    "www.ibselectronics.cn":OTHER, "www.icgoo.net":OTHER, "www.hangtongtech.com.cn":OTHER,
}


def route(url):
    data=urlsplit(url)
    if data.scheme!="https" or not data.path.strip("/"):
        return ""
    return VENDORS.get(data.netloc,"")


def terms(mpn):
    q=quote(mpn,safe="")
    return dict(mainland_search="https://so.szlcsc.com/global.html?k="+q,
                taobao_search="https://s.taobao.com/search?q="+q)


def assign(row, extra):
    primary=row["url"]
    if primary and not route(primary):
        raise ValueError("Recheck origin of the primary catalog entry for "+row["mpn"])
    alternate=row["alternate"]
    history=""
    if alternate and not route(alternate):
        history,alternate=alternate,""
    if alternate==primary:
        alternate=""
    more=extra.get(row["mpn"],{})
    add=more.get("url","")
    if add and not route(add):
        raise ValueError("Unrecognized catalog "+add)
    best=primary or alternate or add
    category=route(best) or SEARCH
    state="No direct listing" if category==SEARCH else "Recheck price, pack and delivery"
    if row["stock"]==0:
        state="Zero stock recorded"
    elif row["retail_state"]=="Mainland tier":
        state="Price tier recorded"
    if row["mainland_search"]!=terms(row["mpn"])["mainland_search"]:
        raise ValueError("Wrong search key")
    row.update(alternate=alternate,reference_only=history,china_class=category,
               china_catalog=best,china_extra=add if add not in (primary,alternate) else "",
               china_check=state,china_note=more.get("check",""),local_quote_confirmed=False,
               **terms(row["mpn"]))
    return row


def prepare(ledger,gaps):
    notes=read("china-observations")
    extra={item["mpn"]:item for item in notes["leads"]}
    assert len(extra)==len(notes["leads"]) and set(extra)<={r["mpn"] for r in ledger}
    words=json.loads(Path(__file__).with_name("china-terms.json").read_text())
    assert set(words)=={r["group"] for r in gaps} and len(words)==len(gaps)
    for row in ledger:
        assign(row,extra)
    groups=[dict(group=g["group"],need=g["need"],search_words=words[g["group"]],
         check=g["action"],source=g["source"],supplier="Open",shanghai_quote="Open",
         approval=0) for g in gaps]
    summary={name:dict(lines=sum(r["china_class"]==name for r in ledger),
                pieces=sum(r["fit"] for r in ledger if r["china_class"]==name))
        for name in (LCSC,MABLE,OTHER,SEARCH)}
    return groups,dict(routes=summary,checks=Counter(r["china_check"] for r in ledger),
        supplemental=len(extra),technical_links=sum(bool(r["reference_only"]) for r in ledger),
        confirmed_local_quotes=0,open_groups=len(groups),approved=0)
