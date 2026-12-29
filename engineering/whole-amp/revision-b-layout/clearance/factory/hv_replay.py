"""Reproduce inspected Power geometry in temporary KiCad projects. Never write active projects."""
import argparse
from pathlib import Path
import os
import subprocess
import sys
from hv_source import HERE,spread_build
from hv_build import build


def run(script,*args):
    print("hv_replay.py  / ",script,flush=True)
    subprocess.run([sys.executable,"-B",str(HERE/("hv_"+script+".py")),*args],check=True)


def replay(include_ground):
    assert __debug__ and os.nice(0)>=18
    with spread_build.build(False) as (old,_),build(False) as (new,_):
        pair = ("--reference",old,"--candidate",new)
        run("inventory","--checked-board",old)
        run("options","--reference",old)
        run("inspect",*pair)
        run("coupling",*pair)
        run("drawing",*pair)
        run("neck",*pair)
        run("losses","--candidate",new)
        run("guard","--candidate",new,"--check")
        if include_ground:
            run("guard","--candidate",new)
    run("returns")
    run("transfer")
    run("verify")


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--repeat-guarded-ground",action="store_true",
                     help="Run one large 0.075 mm solve for comparison. Reserve the memory lane first.")
    replay(cli.parse_args().repeat_guarded_ground)

