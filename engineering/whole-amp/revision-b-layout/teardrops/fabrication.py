"""Compare B1-T with B1. Run KiCad only on temporary project copies."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent / "build-review"
sys.path.insert(0, str(REFERENCE))
from native_jobs import BASE, BOARDS, CLI, digest, read, receipt

TRIAL = BASE.with_name("teardrop-review")
OUTPUT = HERE / "evidence/fabrication.json"


def inventory(root):
    return {str(p.relative_to(root)): digest(p) for p in root.rglob("*")
            if p.is_file() and p.name != "CONTEXT.md" and p.suffix != ".kicad_prl"}


def scratch(tmp):
    folder = Path(tmp) / "engineering/whole-amp/revision-b-layout"
    for root in (BASE, TRIAL):
        shutil.copytree(root, folder / root.name, ignore=shutil.ignore_patterns("*.kicad_prl"))
    for rel in ("../../revision-b/cad/library", "../../../component-selection/footprints",
                "../../libraries", "../../three-board-layout/packages"):
        link = (folder / TRIAL.name / rel).resolve()
        link.parent.mkdir(exist_ok=True, parents=True)
        link.symlink_to((TRIAL / rel).resolve(strict=True), target_is_directory=True)
    return folder


def run(folder, *args):
    subprocess.run([CLI, *args], cwd=folder, check=True, stdout=subprocess.DEVNULL)


def drills(folder, stem):
    run(folder, "pcb", "export", "drill", "--format", "excellon", "--drill-origin", "absolute",
        "--excellon-units", "mm", "--excellon-zeros-format", "decimal", "--excellon-oval-format",
        "alternate", "--excellon-separate-th", "-o", "./", stem + ".kicad_pcb")
    files = {p.stem.split("-")[-1]: p for p in folder.glob("*.drl")}
    assert set(files) == {"PTH", "NPTH"}
    result = {}
    for kind, path in files.items():
        # Keep every command, tool, coordinate, function and slot endpoint. Skip only timestamps.
        lines = [s for s in path.read_text().splitlines()
                 if not s.startswith(("; DRILL file KiCad ", "; #@! TF.CreationDate,"))]
        assert "METRIC" in lines and "G90" in lines and lines[-1] == "M30"
        hits = [s for s in lines if s.startswith("X")]
        slots = sum("G85" in s for s in hits)
        result[kind] = dict(round=len(hits) - slots, slots=slots,
                            sha256=hashlib.sha256("\n".join(lines).encode()).hexdigest())
    return result


def rules(folder, stem, baseline):
    run(folder, "pcb", "drc", "--all-track-errors", "--schematic-parity", "--severity-all",
        "--refill-zones", "--format", "json", "-o", "drc.json", stem + ".kicad_pcb")
    drc = read(folder / "drc.json")
    assert set(drc["included_severities"]) == {"warning", "error", "exclusion"}
    counts = {k: len(drc[k]) for k in ("violations", "unconnected_items", "ignored_checks", "schematic_parity")}
    assert not any(counts.values()), (stem, counts, drc["violations"][:1])

    def erc():
        run(folder, "sch", "erc", "--severity-all", "--format", "json", "-o", "erc.json", stem + ".kicad_sch")
        report = read(folder / "erc.json")
        assert len(report["sheets"]) == baseline["sheets"]
        assert set(report["included_severities"]) == {"warning", "error", "exclusion"}
        found = [dict(page=s["path"], **v) for s in report["sheets"] for v in s["violations"]]
        return [v["key"] for v in report["ignored_checks"]], found

    ignored, issues = erc()
    assert not issues and sorted(ignored) == sorted(baseline["enabled"]), (stem, ignored, issues[:1])
    project = folder / (stem + ".kicad_pro")
    settings = read(project)
    assert "erc" not in settings
    settings["erc"] = {"rule_severities": {k: "warning" for k in ignored}}
    project.write_text(json.dumps(settings))
    skipped, extra = erc()
    assert not skipped and all(v["severity"] == "warning" for v in extra)

    def identities(rows):
        return Counter(json.dumps(v, sort_keys=True) for v in rows)

    assert identities(extra) == identities(baseline["issues"]), stem
    return dict(drc=counts, erc=dict(sheets=baseline["sheets"], violations=len(issues),
                inherited_ignored=sorted(ignored), extra_rule_warnings=Counter(v["type"] for v in extra)))


def verify():
    receipt()
    before, after = inventory(BASE), inventory(TRIAL)
    boards = {f"{key}/{stem}.kicad_pcb" for key, stem in BOARDS.items()}
    changed = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
    assert changed == boards, changed ^ boards
    strict = read(REFERENCE / "evidence/strict.json")
    results = {}
    with TemporaryDirectory(prefix="b1t-drill-") as tmp:
        folder = scratch(tmp)
        def run_board(key):
            stem = BOARDS[key]
            pcb = f"{key}/{stem}.kicad_pcb"
            trial = folder / TRIAL.name / key
            hits = drills(trial, stem)
            assert hits == drills(folder / BASE.name / key, stem), (stem, "drill data changed")
            checks = rules(trial, stem, strict[key])
            result = dict(original=before[pcb], candidate=after[pcb], drills=hits, **checks)
            print(key, hits, checks, flush=True)
            return key, result

        with ThreadPoolExecutor(max_workers=3) as pool:
            results = dict(pool.map(run_board, BOARDS))
    assert before == inventory(BASE) and after == inventory(TRIAL)
    return dict(kicad=subprocess.check_output([CLI, "version"], text=True).strip(),
                unchanged_files=len(before) - len(boards), boards=results, release=False)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Keep Python checks enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    result = verify()
    if args.save:
        OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    else:
        assert result == read(OUTPUT), "B1-T checks differ from the saved fabrication receipt."
