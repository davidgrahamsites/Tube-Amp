"""Join catalog search keys without crediting a local price, stock or direct listing."""
from urllib.parse import urlsplit
import re

from inventory import read


def assign(parts):
    data=read("china-cross-reference")
    assert data["orders"]==0 and data["approved"] is False
    by={p["mpn"]:p for p in parts}
    assert len(by)==len(parts)
    indexed={}
    codes=set()
    for kind in ("observations","indirect"):
        for record in data[kind]:
            key=record["mpn"]
            part=by[key]
            assert key not in indexed and part["china_class"]=="Search only"
            assert not part["code"] and not part["china_catalog"]
            code=record["code"]
            assert code not in codes
            url=urlsplit(record["source"])
            assert url.scheme=="https"
            extra=dict(number=code,ref=record["source"],local="",notice="")
            if kind=="observations":
                assert re.fullmatch(r"C\d+",code)
                assert url.netloc=="www.lcsc.com" and url.path.endswith(code+".html")
                assert all(d["use"].startswith(record["value"]) for d in part["detail"])
                extra.update(local="https://so.szlcsc.com/global.html?k="+code,
                    notice="Use this international code to search LCSC China. Confirm the full manufacturer number. No local listing or price is confirmed.")
            else:
                assert url.netloc=="www.digikey.cn" and code.endswith("-ND")
                assert record["notice"] and key not in url.path
                extra["notice"]=record["notice"]
            codes.add(code)
            indexed[key]=extra
    for p in parts:
        p["cross"]=indexed.get(p["mpn"])
    return parts
