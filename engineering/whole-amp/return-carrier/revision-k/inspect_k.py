"""Reopen the native board with KiCad's Python and compare every H land, trace and via."""
from pathlib import Path
from unittest.mock import patch
import sys
import plan_k as spec
import native_h,readback_h
from plan_k import TAG,NETWORK
if __name__=='__main__':
    assert __debug__
    folder=Path(sys.argv[1])
    with patch.object(native_h,'spec',spec),patch.object(readback_h,'spec',spec),\
            patch.object(native_h,'TAG',TAG),patch.multiple(readback_h,TAG=TAG,NETWORK=NETWORK):
        readback_h.measure(folder,'--check'in sys.argv)
