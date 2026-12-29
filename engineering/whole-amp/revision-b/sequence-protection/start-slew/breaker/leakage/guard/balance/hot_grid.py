"""Run one warm-load lane. Preserve numerical failures separately from electrical failures."""
import json
import multiprocessing as mp
from pathlib import Path
import sys

E = Path(__file__).resolve().parent / "evidence"
LIMITS = [2, 8, 14, 20, 26, 21, 37, 34, 10, 27, 28, 18, 1, 3, 7, 19]


def one(pipe, solve, args, option):
    try:
        pipe.send(solve(args, option))
    except (ValueError, AssertionError, IndexError) as error:
        pipe.send(str(error)[:180])
    finally:
        pipe.close()


def isolated(solve, args, option, seconds):
    ctx = mp.get_context("spawn")
    rx, tx = ctx.Pipe(duplex=False)
    proc = ctx.Process(target=one, args=(tx, solve, args, option))
    proc.start()
    tx.close()
    try:
        if rx.poll(seconds):
            return rx.recv()
        return f"Timed out at {seconds} seconds"
    finally:
        rx.close()
        proc.join(.3)
        if proc.is_alive():
            proc.terminate()
            proc.join()


def run(solve, name, ids, lanes, options, timeout):
    import settled
    lane = int(sys.argv[1])
    assert 0 <= lane < lanes
    points = list(settled.conditions())
    rows = []
    for j, key in enumerate(ids):
        if j % lanes != lane:
            continue
        errors = []
        for option in options:
            r = isolated(solve, points[key], option, timeout)
            if isinstance(r, dict):
                rows.append(dict(id=key, **r, **({} if name == "uniform" else dict(errors=errors))))
                print(key, option, settled.check(r), r["peak"], flush=True)
                break
            errors.append(r)
        else:
            rows.append(dict(id=key, errors=errors))
            print("Unresolved", key, errors, flush=True)
    out = E / f"{name}-{lane}.json"
    if "--save" in sys.argv:
        out.write_text(json.dumps(rows, allow_nan=False, indent=1) + "\n")
    elif name == "uniform":
        assert json.loads(json.dumps(rows, allow_nan=False)) == json.loads(out.read_text())
    return rows
