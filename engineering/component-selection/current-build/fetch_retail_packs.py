"""Read public LCSC mainland item pages for the lines marked stocked in current-purchase.csv."""
import csv
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from html.parser import HTMLParser
from io import StringIO
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from purchase_decisions import stock_input_digest

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "current-purchase.csv"
OUTPUT = HERE / "retail-packs.json"
ITEM_URL = re.compile(r"https://item\.szlcsc\.com/(\d+)\.html")
GAP_SECONDS = 1.5


class ItemPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.reading_data = False
        self.data_chunks = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.reading_data = dict(attrs).get("id") == "__NEXT_DATA__"

    def handle_data(self, text):
        if self.reading_data:
            self.data_chunks.append(text)

    def handle_endtag(self, tag):
        if tag == "script":
            self.reading_data = False


def whole_number(value, minimum=0):
    n = int(value)
    if Decimal(str(value)) != n or n < minimum:
        raise ValueError(f"Invalid piece count {value!r}")
    return n


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def observe(line):
    m = ITEM_URL.fullmatch(line["mainland_url"])
    if not m:
        raise ValueError("Missing canonical mainland item URL")
    request = Request(m[0], headers={"Accept": "text/html"})
    with urlopen(request, timeout=18) as response:
        if response.geturl() != m[0]:
            raise ValueError(f"Unexpected URL {response.geturl()}")
        body = response.read()
    parser = ItemPage()
    parser.feed(body.decode("utf-8"))
    data = json.loads("".join(parser.data_chunks))["props"]["pageProps"]
    storefront = data["webData"]
    part = storefront["productRecord"]
    if (part["productModel"], part["productCode"], str(part["productId"])) != (
        line["current_part"], line["mainland_code"], m[1]
    ):
        raise ValueError("Storefront and order-list identities differ")
    step = whole_number(part["theRatio"], 1)
    if step != whole_number(part["convesionRatio"], 1):
        raise ValueError("Storefront sale-unit conversion fields differ")
    sale_units = whole_number(part["minBuyNumber"], 1)
    minimum = step * sale_units
    fit = whole_number(line["circuit_quantity"], 1)
    buy = max(minimum, ((fit + step - 1) // step) * step)
    gd = whole_number(storefront["gdWarehouseStockNumber"])
    js = whole_number(storefront["jsWarehouseStockNumber"])
    # The item summary price is an unqualified starting price. It cannot price a loose cut.
    # A future source that ties a tier to a retail quantity needs a reviewed adapter.
    return {
        "source_generated_utc": data["pageGeneratedAt"],
        "retrieved_utc": utc_now(),
        "source_sha256": sha256(body).hexdigest(),
        "minimum_sale_units": sale_units,
        "minimum_pcs": minimum,
        "increment_pcs": step,
        "purchase_pcs": buy,
        "excess_pcs": buy - fit,
        "factory_pack_pcs": whole_number(part["productMinEncapsulationNumber"], 1),
        "guangdong_loose_pcs": gd,
        "jiangsu_loose_pcs": js,
        "enough_for_purchase": gd + js >= buy,
        "starting_unit_price_cny": data["price"],
        "starting_price_url": f"https://item.szlcsc.com/product/jpg_{m[1]}.html",
        "verified_unit_price_cny": None
    }


def main():
    source_bytes = SOURCE.read_bytes()
    reader = csv.DictReader(StringIO(source_bytes.decode("utf-8"), newline=""))
    stocked = [line for line in reader if line["retail_status"] == "Enough shown"]
    rows = []
    halt_reason = None
    for index, line in enumerate(stocked):
        row = {
            "mpn": line["current_part"], "code": line["mainland_code"],
            "source_url": line["mainland_url"], "fit_pcs": int(line["circuit_quantity"])
        }
        if index and halt_reason is None:
            time.sleep(GAP_SECONDS)
        if halt_reason is None:
            try:
                row.update(observe(line))
            except HTTPError as exc:
                row["error"] = f"Storefront HTTP {exc.code}"
                if exc.code in {401, 403, 429}:
                    halt_reason = row["error"]
            except (URLError, TimeoutError, KeyError, TypeError, ValueError) as exc:
                row["error"] = str(exc)
        else:
            row["error"] = f"Skipped after {halt_reason}"
        rows.append(row)
    write_receipt(source_bytes, rows, utc_now())


def write_receipt(source_bytes, rows, checked_utc):
    verified = [r for r in rows if "purchase_pcs" in r]
    result = {
        "checked_utc": checked_utc,
        "input_file": SOURCE.name,
        "input_sha256": sha256(source_bytes).hexdigest(),
        "stocked_input_sha256": stock_input_digest(stocked),
        "scope": "Exact stocked order numbers in the current purchasing list. Loose retail quantities for one amp.",
        "basis": "The mainland item record gives minimum sale units and pieces per sale unit. Multiply to get the piece minimum. Round the fitted count up to the next whole sale unit and apply the minimum. Compare that purchase quantity with Guangdong and Jiangsu loose stock. The factory pack is a separate field.",
        "pricing": "The public item summary gives a starting price. The illustrated product page identifies it as yuan from, without a quantity break. Retail tier prices and totals stay open unless a supplier source ties a price to the required quantity.",
        "summary": {
            "stocked_input_lines": len(rows),
            "input_fit_pcs": sum(r["fit_pcs"] for r in rows),
            "verified_pack_lines": len(verified),
            "fit_pcs_on_verified_lines": sum(r["fit_pcs"] for r in verified),
            "purchase_pcs_on_verified_lines": sum(r["purchase_pcs"] for r in verified),
            "excess_pcs_on_verified_lines": sum(r["excess_pcs"] for r in verified),
            "warehouse_sufficient_lines": sum(r["enough_for_purchase"] for r in verified),
            "verified_price_lines": sum(r["verified_unit_price_cny"] is not None for r in verified),
            "basket_price_cny": None
        },
        "rows": rows
    }
    if not verified:
        raise SystemExit("No verified retail quantities. Previous receipt retained.")
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=HERE, delete=False) as stream:
        temporary_path = Path(stream.name)
        try:
            json.dump(result, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        except BaseException:
            temporary_path.unlink(missing_ok=True)
            raise
    temporary_path.replace(OUTPUT)
    print(json.dumps(result["summary"]))


if __name__ == "__main__":
    main()
