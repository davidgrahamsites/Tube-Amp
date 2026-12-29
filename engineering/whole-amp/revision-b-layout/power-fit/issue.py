"""Create or replay the isolated review project. Never overwrite an existing design."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fit_native import (L, D, SRC, BOARD, OUT, MANIFEST, EVIDENCE, STEM, NEW, OLD, LOGIC,
                        SYMBOL, PRETTY, GEOMETRY, read, sha, inputs)
from fit import build
from pincheck import inspect

sys.path.insert(0, str(L / "board-set"))
import validate

FLAGS = dict(release=False, hardware_verified=False, operation_authorized=False)


def inventory(root, source):
    assert root.parent == L and root.is_dir() and not root.is_symlink()
    assert not any(x.is_symlink() for x in root.rglob("*"))
    files = {str(x.relative_to(root)): sha(x) for x in root.rglob("*") if x.is_file()
             and x.parent != root and x.name not in ("CONTEXT.md", "PowerControl_B.kicad_prl")}
    assert set(files) == {k.replace(OLD, NEW) for k in source}
    changed = {k for k, value in source.items() if value != files.get(k)}
    assert changed == {str(k) for k in (SYMBOL, LOGIC, BOARD, PRETTY / (OLD + ".kicad_mod"))}
    assert (root / BOARD).read_text().count("(filled_polygon") > 0
    return dict(sorted(files.items()))


def fill(cli, root):
    print("issue.py checking all board rules, all tracks and parity with a fresh fill", flush=True)
    report = root / "fill.json"
    cmd = [cli, "pcb", "drc", "--all-track-errors", "--severity-all", "--exit-code-violations",
           "--refill-zones", "--save-board", "--schematic-parity", "--format", "json",
           "-o", report, root / BOARD]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    data = read(report)
    assert proc.returncode == 0, (proc.stdout[-550:], proc.stderr[-300:], data["violations"][:3])
    assert data["kicad_version"] == validate.VERSION
    assert not any(data[k] for k in ("violations", "unconnected_items", "schematic_parity", "ignored_checks"))
    return data["included_severities"]


def verify(cli, root, folder, source):
    saved = inventory(root, source)
    print("issue.py checking every pad, part and pin", flush=True)
    pin_map, board = inspect(cli, root, folder)
    print("issue.py candidate", saved[str(BOARD)], flush=True)
    with patch.object(validate, "OUT", root):
        actual = validate.validate(cli, "power", folder)
    assert saved == inventory(root, source)
    return saved, pin_map, actual


def main(cli, check):
    assert validate.VERSION == "10.0.6" == subprocess.check_output([cli, "version"], text=True).strip()
    assert (check and OUT.is_dir()) or (not check and not OUT.exists())
    assert read(GEOMETRY)["pcb_hash"] == sha(SRC / BOARD)
    with TemporaryDirectory(prefix=".fit-power-", dir=L) as temp:
        stage = Path(temp)
        source, copper = build(stage)
        info = fill(cli, stage)
        refill = inventory(stage, source)
        print("issue.py deterministic refill", refill[str(BOARD)], flush=True)
        if check:
            assert inventory(OUT, source) == refill
            candidate, identity, review = verify(cli, OUT, stage, source)
        else:
            candidate, identity, review = verify(cli, stage, stage, source)
            assert candidate == refill
            for k in candidate:
                (OUT / k).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(stage / k, OUT / k)
            assert inventory(OUT, source) == candidate
            for label, target in review["libraries"].items():
                f = (OUT / "power" / label.split("/", 1)[1]).resolve()
                assert f.exists()
                review["libraries"][label] = str(f.relative_to(L.parents[2]))
        assert source == inputs() and review["board_hash"] == identity["candidate"]
        record = dict(parent=sha(MANIFEST), baseline_geometry=sha(GEOMETRY), inputs=source,
                      candidate=candidate, readback=review, kicad=validate.VERSION,
                      factory={k: sha(D / k) for k in ("fit_native.py", "fit.py", "route.py", "mating_fit.py",
                              "pincheck.py", "issue.py")}, verifier=sha(L / "board-set/validate.py"),
                      refill_severities=info, routes_removed=copper.removed, routes_added=copper.pending,
                      **FLAGS)
        for file, content in (("identity.json", {**identity, **FLAGS}), ("project.json", record)):
            target = EVIDENCE / file
            payload = json.dumps(content, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
            if check:
                assert payload == target.read_text(), file
            else:
                assert not target.exists()
                target.write_text(payload)
        print("issue.py checked", len(candidate), "files", review["checks"], flush=True)


if __name__ == "__main__":
    assert __debug__ and sys.argv[2:] in (["--issue"], ["--check"])
    main(sys.argv[1], sys.argv[2] == "--check")
