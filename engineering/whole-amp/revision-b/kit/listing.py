"""Build a local, searchable view from the reviewed parts records."""
import json
import sys
from pathlib import Path

from billing import form
import search_keys
from inventory import E, ROOT

TEMPLATE = Path(__file__).with_name("listing.tmpl")


def catalog():
    parts = form(E/"one-parts.csv")
    loads = form(E/"one-uses.csv")
    for row in parts:
        row["detail"] = [dict(owner=v["owner"],ref=v["ref"],count=v["count"],use=v["use"],
                              check=v["check"],source=v["source"]) for v in loads if v["mpn"]==row["mpn"]]
        assert sum(int(v["count"]) for v in row["detail"])==int(row["fit"])
        for key in ("url","alternate","china_extra","china_catalog","taobao_search","mainland_search","reference_only"):
            url=row[key]
            assert not url or url.startswith(("https://","http://"))
    assert sum(len(r["detail"]) for r in parts)==len(loads)
    search_keys.assign(parts)
    data = json.dumps(parts,ensure_ascii=False,allow_nan=False,separators=(",",":"))
    text = TEMPLATE.read_text()
    assert text.count("@@DATA@@")==1
    return text.replace("@@DATA@@",data.replace("&",r"\u0026").replace("<",r"\u003c").replace(">",r"\u003e"))


if __name__=="__main__":
    path = ROOT/"one-list.html"
    text = catalog()
    if sys.argv[1:]==["--write"]:
        path.write_text(text)
    elif sys.argv[1:]==["--check"]:
        assert text==path.read_text()
    else:
        raise SystemExit("Specify --write or --check")
