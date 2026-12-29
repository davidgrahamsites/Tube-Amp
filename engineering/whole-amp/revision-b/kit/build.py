"""Build a review ledger, unpriced scope and untouched request template for one unit."""
from collections import Counter
import csv
import io
from hashlib import sha256
import json
import sys

import additions
import candidates
import china_routes
import billing
import fabrication
import inventory
import retail
import scope
import service
from inventory import E


def table(rows):
    assert rows
    buf=io.StringIO(newline="")
    wr=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator="\n")
    wr.writeheader()
    wr.writerows(rows)
    return buf.getvalue()


def generate():
    fab = fabrication.fabrication()
    cable, ends, mapping = inventory.cable_ends()
    rows, parts, retired = inventory.positions(mapping)
    sockets, checks = service.service(parts)
    uses = parts+cable+inventory.panel()+sockets+additions.additions()
    assert all(i["approved"]==0 for i in uses)
    assert len(uses)==len({(i["owner"],i["ref"]) for i in uses})
    demand = Counter()
    for item in uses:
        demand[item["mpn"]] += item["count"]
    assert demand["TLV1805DBVR"]==demand["LM7915CT/NOPB"]==1 and not demand["L7915CV"]
    assert demand["1-2199298-2"]==6 and demand["1-2199298-3"]==2
    assert demand["TLV9152IDR"]==1 and demand["C241J155J2SC000"]==2
    assert demand["MF0207FTE52-100R"]>=8 and demand["MFR50SFTE52-100K"]==33
    assert demand["TR100FBE4R70"]==demand["R76MR42204040J"]==1
    assert demand["FMP200JR-52-220K"]==8
    assert demand["MFR50SFTE52-1K5"]==4
    gaps = scope.pending()
    ledger, history = retail.price(uses)
    assert demand == Counter({r["mpn"]:r["fit"] for r in ledger})
    groups,sourcing = china_routes.prepare(ledger,gaps)
    sheet = billing.sheet(ledger, gaps)
    totals = dict(positions=len(rows), origin=Counter(r["origin"] for r in rows if r["origin"]),
        split=Counter(r["category"] for r in rows), retired=len(retired),
        interfaces=len(ends), contact_sites=sum(r["slots"] for r in ends),
        crimp=sum(r["crimp_count"] for r in ends), terminated=sum(r["used"] for r in ends),
        socket_checks=len(checks), gap_groups=len(gaps), terms=len(sheet), demand_lines=len(uses),
        parts=len(ledger), pieces=demand.total(), states=Counter(x["retail_state"] for x in ledger),
        sourcing=sourcing, pricing=retail.totals(ledger), order_quantity=0, hardware_verified=False, delivered_cny=None)
    files = {"positions":rows, "retired":retired, "uses":uses, "sockets":checks,
             "ends":ends, "parts":ledger, "unresolved":gaps, "stock":scope.stock(),
             "quote-template":sheet,"china-groups":groups}
    data = {k+".csv":table(v) for k,v in files.items()}
    freeze = {"candidates":candidates.limits(),"fabrication":fab,"history":history,"summary":totals}
    data.update({k+".json":json.dumps(v,ensure_ascii=False,indent=1,allow_nan=False)+"\n"
                 for k,v in freeze.items()})
    return data, totals


def guard_template(new, path):
    """Replace only this exact previous blank or a generated blank."""
    if not path.exists() or path.read_bytes()==new.encode():
        return
    raw=path.read_bytes()
    # Preserve every filled or edited cell. Reconstruct the earlier form only for known blanks.
    current=new.encode()
    group=b"scope,Cathode protection,1"+b","*len(billing.FIELDS+billing.china_terms.FIELDS)+b"\n"
    if current.count(group)==1 and current.count(b"part,MFR50SFTE52-1K5,4,")==1:
        current=current.replace(group,b"").replace(b"part,MFR50SFTE52-1K5,4,",b"part,MFR50SFTE52-1K5,2,")
        if sha256(raw).hexdigest()=="8e2ed544bcca21cbe799003c39808adfbdb17794db0657953222fd4a6181772f" and raw==current:
            return
    # Only this untouched form may receive the six additional parts.
    old=b"part,FMP200JR-52-220K,2,"
    now=b"part,FMP200JR-52-220K,8,"
    if (sha256(raw).hexdigest()=="125c755b4395bda97a4040a81f86ccdf4108b21cbfb6f6d4670117587788c85e"
            and raw.count(old)==1 and raw.replace(old,now)==current):
        return
    # U7 moved in the alphabetical list. Accept only its one changed line on the previous blank.
    if sha256(raw).hexdigest()=="ccaf1c23916e9db806c64506ba72b3819b15ba21846288d0a46f8aa12745ff50":
        moved=raw.replace(b"part,L7915CV,1,",b"part,LM7915CT/NOPB,1,")
        if moved!=raw and any(Counter(v.splitlines(keepends=True))==Counter(current.splitlines(keepends=True))
                              for v in (moved,moved.replace(old,now))):
            return
    if (sha256(raw).hexdigest()=="ca884b9b8a5d52563e6eece8cba6c226875364429b5367329bc13e88bd2790f6"
            and raw.replace(b"TLV1805IDBVR",b"TLV1805DBVR")==new.encode()):
        return
    if sha256(raw).hexdigest()=="a4f70f31e305c59f49a510cb093a6f16ab527331cf97e36b552fe687a39cef4e":
        return
    raise ValueError("Preserve the quote file. Check it against the previous blank before replacement.")


def main():
    data, totals = generate()
    check = sys.argv[1:]==["--check"]
    if not check and sys.argv[1:]!=["--write"]:
        raise SystemExit("Use --check or --write")
    if not check:
        guard_template(data["quote-template.csv"], E/"one-quote-template.csv")
    for name, text in data.items():
        out = E/("one-"+name)
        if check:
            assert out.read_bytes()==text.encode("utf-8"), str(out)
        else:
            out.write_text(text, encoding="utf-8")
    print(json.dumps(totals))


if __name__=="__main__":
    main()
