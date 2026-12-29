"""Independent checks of pack arithmetic, drawing coverage, held releases, and stale inputs."""
from copy import deepcopy
from datetime import date
from decimal import Decimal as D
from hashlib import sha256
from unittest.mock import patch

import billing
import build
from inventory import E, ROOT, read, cable_ends, positions
import retail


def should_fail(fn, exception=AssertionError):
    try:
        fn()
    except exception:
        return
    raise AssertionError("Invalid study input was accepted")


def discharge():
    data = read("dump")
    assert not data["hardware_verified"] and data["approved_order"] == 0
    assert data["damped_sha256"] == sha256((E/"damped.json").read_bytes()).hexdigest()
    base = read("damped")["faults"]
    groups = set()
    cases = []
    for group in data["groups"]:
        groups.add((group["R234_ohm"],group["C221_uF"],group["Q201_ohm"]))
        assert [x["base"] for x in group["cases"]]==list(range(128))
        for pair in group["cases"]:
            args = base[pair["base"]]["uncontrolled"]["inputs"]
            uncontrolled, limited = pair["uncontrolled"], pair["limited"]
            assert uncontrolled["inputs"] == {**args, "case_ohm":group["R234_ohm"]}
            assert limited["local_uF"] == base[pair["base"]]["limited"]["local_uF"]
            cmd = limited["inputs"]["command"]
            assert abs(cmd["clamp_us"]-uncontrolled["qualified_us"]-10)<1.e-7
            assert abs(cmd["breaker_us"]-uncontrolled["qualified_us"]-25)<1.e-7
            assert cmd["open"] and cmd["shunt"] and limited["samples"]>1000
            cases.append(limited)
    assert groups=={(r,c,s) for r in (2.565,2.835) for c in (.9,1.1) for s in (.03,.15)}
    assert len({p["deck"] for p in cases})==len(cases)==1024
    keys = ("peak_V","far_peak_V","shunt_peak_A","shunt_J")
    peaks = {k:max(p[k] for p in cases) for k in keys}
    assert 5.6569<max(peaks["peak_V"],peaks["far_peak_V"])<5.657
    assert 2.249<peaks["shunt_peak_A"]<2.25 and .001577<peaks["shunt_J"]<.001578
    assert len(data["stuck"])==4
    for q in data["stuck"]:
        i=13.2/(q["feed_count"]*7.346845+q["R234_ohm"])
        assert abs(i*i*q["R234_ohm"]-q["R234_W"])<1e-9
        assert abs(i*i*7.346845-q["each_feed_W"])<1e-9
    return peaks


def pricing():
    parts=billing.form(E/"one-parts.csv")
    by={r["mpn"]:r for r in parts}
    assert len(parts)==len(by)==230
    assert '0805CG152J500NT' not in by
    assert [by[q]['fit'] for q in ('08055A152FAT2A','08055A821FAT2A','0805CG821J500NT')]==['1','1','2']
    assert sum(int(x["fit"]) for x in parts)==673
    grid=by['MFR50SFTE52-1K5']
    assert (grid['code'],grid['fit'],grid['retail_pcs'],grid['extra'])==('C173144','4','20','16')
    assert set(grid['uses'].split(' | '))=={'Main R3 x1','Main R8 x1','Output sockets R36 x1','Output sockets R37 x1'}
    stems=by["FMP200JR-52-220K"]
    assert (stems['code'],stems['fit'],stems['retail_pcs'],stems['extra'])==('C1759543','8','10','2')
    assert set(stems['uses'].split(' | '))=={'PowerControl R'+str(i)+' x1' for i in (501,502,544,545,546,547,548,549)}
    assert all(x["approved"]=="0" and x["assembly_qualified"]=="False" for x in parts)
    live = {q["query"]:q for q in read("one-mainland")["records"]}
    for row in parts:
        if row["retail_state"] not in (retail.PAST,retail.FRESH):
            assert not row["estimate_cny"]
            continue
        q=int(row["retail_pcs"])
        rate=D(row["unit_cny"])
        assert D(row["estimate_cny"])==q*rate and q<=int(row["stock"])
        assert q==int(row["fit"])+int(row["extra"])
        if row["retail_state"]==retail.FRESH:
            offer,=live[row["mpn"]]["offers"]
            n=offer["step"]
            packs=q//n
            assert n==offer["conversion"] and packs*n==q
            assert int(row["fit"])>(packs-1)*n or packs==offer["minimum_sales"]
            assert offer["gd"]+offer["js"]>=q
            bands=[t for t in offer["tiers"] if t["startPurchasedNumber"]<=packs]
            assert D(str(bands[-1]["thePrice"]))==rate
    assert [(by[k]["fit"],by[k]["retail_pcs"]) for k in ("1-2199298-2","1-2199298-3")]==[("6","10"),("2","17")]
    assert sum(D(by[k]["estimate_cny"]) for k in ("1-2199298-2","1-2199298-3"))==D("45.3052")
    assert not any(by[k]["estimate_cny"] for k in ("1650HA","0031.2323","1766796","0033.4032","0031.2308"))
    assert retail.retail_count(6,5,5)==10 and retail.retail_count(11,3,4)==11
    assert retail.retail_count(10,5,None) is None
    should_fail(lambda:retail.retail_count(0,5,5),ValueError)
    test=deepcopy(live["1-2199298-2"]["offers"][0])
    test["tiers"][0]["thePrice"]*=2
    assert retail.tier(test,2) is None
    test["guide"]=True
    assert retail.tier(test,2) is None
    assert by["1766796"]["fit"]=="2"


def sourcing():
    import china_routes as cn
    import urllib.parse
    a=billing.form(E/"one-parts.csv")
    b=billing.form(E/"one-china-groups.csv")
    by={r["mpn"]:r for r in a}
    assert len(a)==len(by)==230 and len(b)==35
    cases={r["group"] for r in billing.form(E/"one-unresolved.csv")}
    assert {r["group"] for r in b}==cases and all(r["approval"]=="0" for r in b)
    assert all(r["search_words"] and r["supplier"]=="Open" for r in b)
    assert "Ragin Cajun" in next(r["need"] for r in b if r["group"]=="Speaker")
    assert sum(x["china_check"]=="Zero stock recorded" for x in a)==12
    assert sum(bool(x["reference_only"]) for x in a)==26
    for r in a:
        assert not r["china_catalog"] or cn.route(r["china_catalog"])==r["china_class"]
        assert all(cn.route(r[k]) for k in ("url","alternate","china_extra") if r[k])
        assert (r["china_class"]==cn.SEARCH)==(r["china_catalog"]=="")
        assert r["local_quote_confirmed"]=="False"
        for name,key in (("taobao_search","q"),("mainland_search","k")):
            parsed=urllib.parse.urlsplit(r[name])
            assert urllib.parse.parse_qs(parsed.query)=={key:[r["mpn"]]}
    for name in ("1650HA","372JX"):
        assert by[name]["china_check"]=="Zero stock recorded"
    assert by["TLV1805DBVR"]["china_catalog"]=="https://item.szlcsc.com/737180.html"
    assert "tubetown" in by["372JX"]["reference_only"] and not by["372JX"]["alternate"]
    assert not cn.route("https://item.szlcsc.com.example.com/a")
    assert not cn.route("https://www.mouser.com/example")
    assert not cn.route("https://www.digikey.cn@example.com/a")
    assert "L7915CV" not in by
    u7=by["LM7915CT/NOPB"]
    assert u7["uses"]=="PowerControl U7 x1" and u7["fit"]=="1"
    assert u7["china_catalog"]=="https://item.szlcsc.com/3069749.html" and u7["code"]=="C2865072"
    assert not any(u7[k] for k in ("stock","price_source","unit_cny","estimate_cny","other_estimate_cny"))
    seen=read("china-observations")
    assert seen["order_quantity"]==0 and not seen["approved"]
    for r in seen["leads"]:
        assert cn.route(r["url"]) and r["mpn"] in by
    for r in seen["substitutes"]:
        assert r["target"] in by and r["mpn"] not in by
        assert r["package"]=="0805" and r["dielectric"]=="C0G"
        assert r["pF"]=={"08055A152FAT2A":1500,"08055A821FAT2A":820}[r["target"]]
    for r in seen["ruled_out"]:
        assert r["mpn"] not in by and r["target"] in by


def worksheet():
    t=billing.form(E/"one-quote-template.csv")
    today=date(2026,12,25)
    def estimate(a):
        return billing.quote(a,t,today)
    assert estimate(t)["with_correction_cny"] is None
    test=deepcopy(t)
    for r in test:
        r.update(supply="synthetic",quote_id="example",valid_until="2026-12-26",minimum="1",
                 step="1",quoted_pcs=r["required"],available_pcs=r["required"],
                 unit_cny="1",identity_checked="yes",package_checked="yes",
                 seller_country="CN",payment_method="WeChat Pay",shanghai_delivery_checked="yes",
                 source_record="synthetic test")
    assert estimate(test)["with_correction_cny"]=="715.00"
    assert estimate(test)["before_correction_cny"]=="714.00"
    assert not estimate(test)["purchase_approved"]
    legacy=[{k:v for k,v in r.items() if k not in billing.china_terms.FIELDS} for r in test]
    assert estimate(legacy)["with_correction_cny"] is None
    assert estimate(legacy)["covered"]==2  # tax and allowance only
    for item in ("part","scope","charge"):
        for field,bad in (("seller_country","US"),("seller_country",""),("payment_method","bank"),
                          ("shanghai_delivery_checked","no"),("source_record",""),("source_record","TBD")):
            sample=deepcopy(test)
            next(r for r in sample if r["item"]==item)[field]=bad
            result=estimate(sample)
            assert result["with_correction_cny"] is None and len(result["issues"])==1
    sample=deepcopy(test)
    sample[0].update(seller_country="中国",payment_method="支付宝")
    assert estimate(sample)["with_correction_cny"]=="715.00"
    sample[0].update(seller_country="owned",payment_method="",shanghai_delivery_checked="")
    assert estimate(sample)["with_correction_cny"] is None
    sample[0].update(unit_cny="0",quote_id="included/on-hand")
    assert estimate(sample)["with_correction_cny"]=="713.00"
    next(r for r in sample if r["item"]=="scope").update(seller_country="owned",
        unit_cny="0",quote_id="included/not-an-item",payment_method="",shanghai_delivery_checked="")
    assert estimate(sample)["with_correction_cny"] is None
    for name,bad in (("valid_until","2026-12-24"),("identity_checked","no"),("package_checked",""),
                     ("available_pcs","0"),("quoted_pcs","876"),("unit_cny","0")):
        sample=deepcopy(test)
        sample[0][name]=bad
        assert estimate(sample)["with_correction_cny"] is None
    for name,bad in (("unit_cny","NaN"),("unit_cny","-1"),("minimum","0"),("step","0"),("required","78")):
        sample=deepcopy(test)
        sample[0][name]=bad
        should_fail(lambda:estimate(sample),ValueError)
    should_fail(lambda:estimate(test[:-1]),ValueError)
    should_fail(lambda:estimate(test+[test[0]]),ValueError)


def check():
    files,summary=build.generate()
    for name,encoded in files.items():
        assert (E/("one-"+name)).read_bytes()==encoded.encode(),name
    assert (summary["terms"],summary["gap_groups"],summary["demand_lines"])==(272,35,586)
    assert summary["crimp"]==79 and summary["terminated"]==160
    assert summary["origin"]=={"T16 trial":6,"T08 trial":117,"B drawing":254}
    assert sum(r["pins"] for r in read("one-fabrication")["records"])==1074
    for r in read("one-fabrication")["records"]:
        assert not r["production_files"] and r["approved_boards"]==0 and set(r["checks"].values())=={"hold"}
    for tag in ("sockets","uses","unresolved"):
        for r in billing.form(E/("one-"+tag+".csv")):
            assert r["approved"]=="0"
            rel,_,anchor=r["source"].partition("#")
            assert (ROOT/rel).is_file(),rel
            if anchor:
                assert 'id="'+anchor+'"' in (ROOT/rel).read_text(),anchor
    mapping=cable_ends()[2]
    mapping["JM031"]=("bad","bad")
    should_fail(lambda:positions(mapping))
    altered=read("positions")
    altered["approved_quantity"]=1
    with patch("inventory.read",side_effect=lambda s:altered if s=="positions" else read(s)):
        should_fail(lambda:positions({}))
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        blank=files["quote-template.csv"]
        path=type(E)(tmp)/"test.csv"
        build.guard_template(blank,path)
        path.write_text(blank)
        build.guard_template(blank,path)
        socket_prior=build.table([r for r in billing.form(path) if r["reference"]!="Cathode protection"])
        socket_prior=socket_prior.replace("part,MFR50SFTE52-1K5,4,","part,MFR50SFTE52-1K5,2,")
        assert socket_prior!=blank
        path.write_text(socket_prior)
        build.guard_template(blank,path)
        should_fail(lambda:build.guard_template(blank+"extra",path),ValueError)
        path.write_text(socket_prior.replace("part,MFR50SFTE52-1K5,2,","part,MFR50SFTE52-1K5,2,quote"))
        should_fail(lambda:build.guard_template(blank,path),ValueError)
        assert ",2,quote" in path.read_text()
        intermediate=socket_prior.replace("part,FMP200JR-52-220K,8,","part,FMP200JR-52-220K,2,")
        assert intermediate!=blank
        path.write_text(intermediate)
        build.guard_template(blank,path)
        should_fail(lambda:build.guard_template(blank+"altered",path),ValueError)
        path.write_text(intermediate.replace("part,FMP200JR-52-220K,2,","part,FMP200JR-52-220K,2,quote"))
        should_fail(lambda:build.guard_template(blank,path),ValueError)
        assert ",2,quote" in path.read_text()
        path.write_text(intermediate)
        rows=billing.form(path)
        parts=[r for r in rows if r["item"]=="part"]
        next(r for r in parts if r["reference"]=="LM7915CT/NOPB")["reference"]="L7915CV"
        prior=build.table(sorted(parts,key=lambda r:r["reference"])+rows[len(parts):])
        assert prior!=blank
        path.write_text(prior)
        build.guard_template(blank,path)
        should_fail(lambda:build.guard_template(blank+"altered",path),ValueError)
        path.write_text(prior.replace("part,L7915CV,1,","part,L7915CV,1,owner"))
        should_fail(lambda:build.guard_template(blank,path),ValueError)
        path.write_text(prior+"user record")
        should_fail(lambda:build.guard_template(blank,path),ValueError)
        assert path.read_text()==prior+"user record"
        path.write_text(blank+"user record")
        should_fail(lambda:build.guard_template(blank,path),ValueError)
        assert path.read_text()==blank+"user record"
    worksheet()
    pricing()
    sourcing()
    print("Verified",summary["terms"],"worksheet lines and 1,024 cases",discharge())


if __name__=="__main__":
    check()
