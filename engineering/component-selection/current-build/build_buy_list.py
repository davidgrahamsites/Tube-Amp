"""Publish the shopping sheet and order files from the saved procurement records."""
from datetime import datetime
import json
from string import Template

from build_filter_trial_orders import write_filter_trial_orders
from build_buy_tables import HERE, load_rows, main_wire_table, read_csv, render_tables, write_csvs


def main():
    snapshot = json.loads((HERE / "buy-list-stock.json").read_text())
    checked = datetime.fromisoformat(snapshot["checked_utc"]).strftime("%B %d, %Y").replace(" 0", " ")
    rows = load_rows()
    board = [row for row in rows if row["stage"] == "board"]
    imports = [row for row in rows if row["stage"] == "imports"]
    fixture = [row for row in rows if row["stage"] == "fixture"]
    filter_parts = fixture + [row for row in rows if row["stage"] == "filter_loads"]
    harness = [row for row in rows if row["stage"] == "harness"]
    import_items = {
        (row["商品编号"], row["型号"], int(row["单套用量"])) for row in read_csv("mainland-one-amp.csv")
    }
    stocked_items = {(row["supplier_code"], row["part"], row["use"]) for row in board}
    if stocked_items != import_items:
        raise ValueError("The saved board import differs from the current stock check. Reconcile the list before publication.")
    positions = json.loads((HERE / "three-board-purchase-position-counts.json").read_text())["physical_board_totals"]
    context = dict(
        listed_sites=positions["listed_in_board_order"], board_sites=positions["physical_component_sites"],
        omitted_sites=positions["omitted_from_current_build"], open_sites=positions["remaining_open"],
        wire_lands=positions["wire_lands"],
        checked=checked, part_count=len(board) + len(imports), board_lines=len(board),
        main_wires=main_wire_table(),
        board_use=sum(int(row["use"]) for row in board),
        board_use_total=sum(int(row["use"]) for row in board + imports),
        board_order=f'{sum(int(row["order"]) for row in board):,}',
        fixture_use=sum(int(row["use"]) for row in fixture),
        fixture_order=sum(int(row["order"]) for row in fixture),
        filter_use=sum(int(row["use"]) for row in filter_parts),
        filter_order=sum(int(row["order"]) for row in filter_parts),
        harness_use=sum(row["use"] for row in harness),
        harness_order=sum(row["order"] for row in harness),
        harness_lines=len(harness),
    )
    page = Template((HERE / "current-buy-list.template").read_text()).substitute(render_tables(rows), **context)
    (HERE / "current-buy-list.html").write_text(page)
    write_csvs(rows)
    write_filter_trial_orders()


if __name__ == "__main__":
    main()
