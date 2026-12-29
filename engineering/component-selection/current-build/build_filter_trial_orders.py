"""Write mainland order files for the passive filter, active equalizer and powered driver."""
import json

from build_buy_tables import HERE, write_mainland_import


def write_order(filename, rows, quantities):
    codes = [row["supplier_code"] for row in rows]
    if len(set(codes)) != len(codes) or set(codes) != set(quantities):
        raise ValueError(f"Check the distinct SKUs for {filename}")
    if any(not 0 < row["use"] <= quantities[row["supplier_code"]] for row in rows):
        raise ValueError(f"Fitted quantities must fit the quoted order for {filename}")
    write_mainland_import(filename, rows)


def write_filter_trial_orders():
    trial = json.loads((HERE / "passive-return-trial-parts.json").read_text())
    groups = trial["groups"]
    standalone = trial["standalone_equalizer"]
    scenarios = trial["purchase_scenarios"]
    supports = standalone["support_rows"]
    parts = {row["supplier_code"]: row for row in trial["rows"] + supports}
    minimums = {code: offer["minimum_pcs"] for code, offer in trial["offers"].items()}
    minimums.update({row["supplier_code"]: row["minimum_pcs"] for row in supports})
    jobs = (
        (standalone["passive_csv"], groups["divider"] + groups["passive"],
         scenarios["passive_only_from_empty_cart"]),
        (standalone["one_stage_csv"], groups["divider"] + groups["sallen_key"] +
         [row["supplier_code"] for row in supports], scenarios["complete_one_stage_from_empty_cart"]),
    )
    for filename, codes, quoted in jobs:
        if {code: minimums[code] for code in codes} != quoted:
            raise ValueError(f"Check the saved single-kit minima for {filename}")
        write_order(filename, [parts[code] for code in codes], quoted)

    driver = trial["one_stage_driver"]
    rows = driver["mainland_rows"]
    quantities = {}
    for row in rows:
        minimum = row["minimum_pcs"]
        step = row["order_step_pcs"]
        extra = max(0, row["use"] - minimum)
        order = minimum + ((extra + step - 1) // step) * step
        if order != row["order"]:
            raise ValueError(f"Check the single-kit pack size for {row['part']}")
        quantities[row["supplier_code"]] = order
    write_order(driver["mainland_csv"], rows, quantities)


if __name__ == "__main__":
    write_filter_trial_orders()
