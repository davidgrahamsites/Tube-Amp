"""Audit an isolated pair of checked boards. Do not run an electrical solver."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
from hv_source import CACHE, REF, RESULT, BASE, baseline, read,sha,spread_build
from hv_build import CHECK, build,save
from hv_interlayer import measure
from hv_ground import study
from adapter import load_board
from mesh import digest


@contextmanager
def pair(args):
    if args.reference or args.candidate:
        assert args.reference and args.candidate
        assert args.candidate.resolve().is_relative_to(CACHE.resolve())
        assert sha(args.reference)==BASE and sha(args.candidate)==read(CHECK)["audit"]["board_hash"]
        yield args.reference,args.candidate
    else:
        with spread_build.build(False) as (a,_),build(False) as (b,_):
            yield a,b


def parser():
    cli = argparse.ArgumentParser()
    cli.add_argument("--reference",type=Path)
    cli.add_argument("--candidate",type=Path)
    cli.add_argument("--record",action="store_true")
    return cli


def survey(oldpath,path):
    a,b = baseline(oldpath),load_board(path)
    assert a.edge==b.edge and a.stackup==b.stackup
    previous = read(REF/"thermal-inputs.json")["copper"]["trial"]
    now = digest(b)
    assert set(previous)==set(now) and len(now)==115
    delta = sorted(k for k in now if now[k]!=previous[k])
    assert delta==["B_PRE","B_RAW","GND","HV_A"],delta
    info = measure(oldpath,path,a,b)
    ground = study(a,b)
    return dict(inputs={p.name:sha(p) for p in (CHECK,REF/"thermal-inputs.json",RESULT/"inventory.json")},
          changed_from_spread=delta, copper=now, geometry=info, ground=ground,
          requires_fresh_plane=True, hardware_verified=False, release=False)


if __name__=="__main__":
    args = parser().parse_args()
    with pair(args) as (a,b):
        data = survey(a,b)
    out = RESULT/"inspection.json"
    if args.record:
        save(out,data)
    assert read(out)==json.loads(json.dumps(data))
    g = data["ground"]
    print(data["changed_from_spread"],g["removed_mm2"],g["old_plane"],flush=True)

