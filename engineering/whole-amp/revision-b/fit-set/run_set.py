"""Save one auditable record for each assembly and each input frequency."""
from pathlib import Path
import sys,json
import fit_model as m
from fit_model import bound, rm, read, sha
STAMP = {**m.STAMP,Path(__file__).name:sha(Path(__file__))}


def run(folder,member,targets,check):
    root = folder / "grade-set"
    root.mkdir(exist_ok=True)
    specimen = m.build(folder,member)
    original, fit, _ = specimen
    for hz in targets:
        q, fixture = m.tone(specimen,hz)
        key = f"g{member:02}-{hz}"
        filename = root/(key+".json")
        expected = dict(source=STAMP, member=member, selected_hz=original["hz"], request=q,
                        fit=fit, active=rm.fixture_hash(fixture), release=False,hardware_verified=False)
        if not check and not filename.is_file():
            print("run_set.py start", key, fit["final"][:13], flush=True)
            data = bound.solve.measure(fixture,q,q["steps"],18)
            for r in data["loads"]:
                bound.split(q,r)
            record = dict(expected,result=data)
            tmp = filename.with_suffix(".tmp")
            tmp.write_text(json.dumps(record,allow_nan=False,separators=(",",":"))+"\n")
            tmp.replace(filename)
        record = read(filename)
        data = record.pop("result")
        assert record == json.loads(json.dumps(expected,allow_nan=False))
        limits = rm.LIMITS[str(hz)]
        assert tuple(data["limits_V"]) == tuple(limits) and data["checked_cycles"]==1
        a, = data["levels"]
        assert a["cycle"]==18 and data["minimum"]==a==data["maximum"]
        value = a["peak_V"]
        assert a["margin_V"] == min(value-limits[0],limits[1]-value)
        assert [v["cycle"]for v in data["loads"]] == [17,18]
        assert max(abs(v["error_W"]) for v in data["loads"]) < .001
        if hz==original["hz"]:
            assert record["active"] == fit["transient"]
        if member in (1,2) and hz==20000:
            ref = read(m.R/"evidence/fitted-switching.json")
            oracle, = [row for row in ref["cases"] if row["khz"]==400 and row["key"]==m.drive.NAMES[member]]
            assert abs(a["peak_V"]-oracle["average"]["levels_Vpk"][-1])<.0001
        print("run_set.py verified",key,hz,round(value,6),round(a["margin_V"],6),flush=True)


if __name__=="__main__":
    assert __debug__
    directory = Path(sys.argv[1])
    for tag in sys.argv[2:]:
        if tag == "--check":
            continue
        start, stop, freq = map(int,tag.split(":"))
        for index in range(start,stop+1):
            original = m.bank.BASE[index-1]["hz"]
            targets = [original] if freq==-1 else ([hz for hz in m.TONES if hz!=original] if freq==0 else [freq])
            run(directory,index,targets,"--check" in sys.argv)
