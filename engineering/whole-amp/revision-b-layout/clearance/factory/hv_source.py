"""Bind this study to the exact checked spread project. Never alter its inputs."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
LAYOUT = HERE.parents[1]
RESULT = HERE.parent/"evidence"
SPREAD = LAYOUT/"spread"
REF = SPREAD/"evidence"
sys.path.insert(0,str(SPREAD/"factory"))
import spread_build
from spread_plan import changes, E, read, sha, SOURCE
from work import CACHE
from distances import entry
from spread_insulation import assembled

BASE = "2f9ca1dc0616c15660d5c3d19cb9d3e84f82465d69ff8e19fec7917d8d6df8db"
WINDOW = (118.,0.,275.,108.)
HV_LEVELS = {"bias","dry","red","mid","bulk","elevation","plates"}


def baseline(path):
    from adapter import load_board,version
    from mesh import digest
    assert path.resolve().is_relative_to(CACHE.resolve()) and sha(path)==BASE
    manifest = read(REF/"thermal-inputs.json")
    receipt = read(REF/"checks.json")
    assert manifest["pcb_hash"]==receipt["audit"]["board_hash"]==BASE
    assert manifest["revision"]==version()
    assert all(sha(REF/name)==h for name,h in manifest["products"].items())
    board = load_board(path)
    assert not board.stackup.defaults_used and len(board.copper_layers)==8
    assert digest(board)==manifest["copper"]["trial"]
    assert len(board.tracks)==len(assembled(changes()[2]))==1015
    return board

