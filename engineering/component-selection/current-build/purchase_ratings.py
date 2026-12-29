"""Show exact component ratings on purchase rows without changing the order."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def include_part_ratings(rows):
    """Add limits by exact order code. Preserve supplier, quantity and fit fields."""
    by_part = {}
    for group in json.loads((HERE / "purchase-ratings.json").read_text()):
        source = group["source"]
        if not source.startswith("https://") and not (HERE / source).is_file():
            raise ValueError(f"Missing rating evidence: {source}")
        for part in group["parts"]:
            if part in by_part or not group["rating"].strip():
                raise ValueError(f"Duplicate or empty rating for {part}")
            by_part[part] = group["rating"]
    for row in rows:
        if row["stage"] in {"holds", "do_not_fit", "powered_load"}:
            continue
        rating = by_part.get(row.get("part"))
        if not rating and row["stage"] in {"board", "imports"}:
            rating = "Rating unverified. Check the exact part before ordering."
        if not rating or rating in row["item"]:
            continue
        # Some source labels already carry part of the specification.
        item = row["item"].rstrip(".")
        known = item.replace("±", "").replace(",", " ").split()
        fields = [field for field in rating.split(", ")
                  if not (field.startswith("±") and field[1:] in known)
                  and field not in item]
        if fields:
            row["item"] = item + " · " + ", ".join(fields)
    return rows
