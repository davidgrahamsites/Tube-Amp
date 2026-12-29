"""Rebuild the local candidate. Apply only its three-file patch in a second empty cache."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from work import (CACHE, HERE, KICAD, KPY, LAND, OUT, SHEET, SOURCE,
                  inputs, read, set_footprints, sha, source_checks, stage)

TARGETS = (Path("power") / SOURCE.name, Path("power") / SHEET, LAND)
PATCH = OUT / "j1109.patch"
CHECK = OUT / "checks.json"


def command(argv, *, cwd=None):
    p = subprocess.run(list(map(str, argv)), text=True, cwd=cwd,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.stderr:
        print(p.stderr.strip(), file=sys.stderr, flush=True)
    if p.stdout:
        print(p.stdout.strip(), flush=True)
    if p.returncode and "-o" in argv:
        path = Path(argv[argv.index("-o")+1])
        if path.exists():
            report = read(path)
            for field in ("violations", "schematic_parity", "unconnected_items"):
                for v in report.get(field, []):
                    print(v["description"], [i["description"] for i in v["items"]], file=sys.stderr)
    p.check_returncode()
    return p


def patch_source(old, new):
    for path in TARGETS:
        before = old / path
        after = new / path
        assert before.exists() == (path != LAND) and after.is_file()
        p = subprocess.run(["diff", "-U3", str(before) if before.is_file() else "/dev/null",
                            str(after)], text=True, capture_output=True)
        assert p.returncode == 1 and not p.stderr, p.stderr
        src = "a/" + str(path) if before.is_file() else "/dev/null"
        yield "--- " + src + "\n+++ b/" + str(path) + "\n"
        yield "".join(p.stdout.splitlines(keepends=True)[2:])


def patch_round_trip(tmp, export):
    first = tmp / "native"
    second = tmp / "replay"
    first.mkdir()
    second.mkdir()
    stage(first)
    target = stage(second)
    set_footprints(first)
    command([KPY, "-B", HERE / "native.py", first])
    proposed = tmp / PATCH.name
    proposed.write_text("".join(patch_source(second, first)))
    if not export:
        assert PATCH.read_bytes() == proposed.read_bytes(), "Rebuilt patch changed"
    for flags in (["--check"], []):
        command(["git", "apply", "--whitespace=nowarn", *flags, proposed], cwd=second)
    hashes = {str(path): sha(second / path) for path in TARGETS}
    assert hashes == {str(path): sha(first / path) for path in TARGETS}
    for f in SOURCE.parent.iterdir():
        if f.suffix not in (".kicad_sch", ".kicad_pro", ".kicad_dru"):
            continue
        if f.name != SHEET:
            assert sha(second / "power" / f.name) == sha(f)
    return target, proposed, hashes


def check_files(target):
    """Run both native checkers on the freshly replayed board."""
    data = {}
    tests = [("sch", target.with_suffix(".kicad_sch"), ["erc"]),
             ("pcb", target, ["drc", "--all-track-errors", "--schematic-parity",
                              "--refill-zones", "--save-board"])]
    for kind, source, args in tests:
        result = target.parent.parent / (kind + ".json")
        p = command([KICAD, kind, *args, "--format", "json", "--exit-code-violations",
                     "--severity-all", "-o", result, source])
        raw = read(result)
        assert set(raw["included_severities"]) == {"error", "warning", "exclusion"}
        receipt = {"exit": p.returncode, "severities": raw["included_severities"]}
        if kind == "sch":
            receipt["inherited_ignored"] = [k["key"] for k in raw["ignored_checks"]]
            assert set(receipt["inherited_ignored"]) == {"single_global_label", "four_way_junction",
                                                         "simulation_model_issue", "footprint_filter"}
            receipt["sheets"] = len(raw["sheets"])
            assert receipt["sheets"] == 26
            receipt["violations"] = sum(len(s["violations"]) for s in raw["sheets"])
            assert receipt["violations"] == 0
        else:
            for field in ("violations", "schematic_parity", "unconnected_items", "ignored_checks"):
                receipt[field] = len(raw[field])
                assert not raw[field], field
        data[kind] = receipt
    command([KPY, "-B", HERE / "inspect_board.py", target])
    return data


@contextmanager
def build(export=False):
    assert __debug__ and not sys.flags.optimize, "Run without Python optimization"
    CACHE.mkdir(exist_ok=True, parents=True)
    before = source_checks()
    with TemporaryDirectory(prefix="J1109-", dir=CACHE) as work:
        temp = Path(work)
        target, proposed, hashes = patch_round_trip(temp, export)
        checks = check_files(target)
        survey = read(target.parent.parent / "survey.json")
        assert survey["board_hash"] == sha(target)
        assert sha(SOURCE.with_suffix(".kicad_pro")) == sha(target.with_suffix(".kicad_pro"))
        assert sha(SOURCE.with_suffix(".kicad_dru")) == sha(target.with_suffix(".kicad_dru"))
        assert before == inputs()
        record = dict(release=False, inputs=before, patch_sha256=sha(proposed),
                      kicad_version=command([KICAD, "version"]).stdout.strip(),
                      replay_byte_match_before_refill=hashes, erc_drc=checks, audit=survey)
        if not export:
            assert record == read(CHECK), "Review the fresh checks against checks.json"
        yield target, record
        assert inputs() == before
        if export:
            PATCH.write_bytes(proposed.read_bytes())
            CHECK.write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    print("replay.py  /  isolated J1109 patch and native checks", flush=True)
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true", help="Replace this trial's patch and checks.")
    options = parser.parse_args()
    with build(options.record) as (_, evidence):
        print(json.dumps(evidence["erc_drc"], indent=2))

