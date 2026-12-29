"""Compare every KiCad copper, mask and paste aperture with the H placement."""
from pathlib import Path
from unittest.mock import patch
import sys
from plan_h import shapes,save
import windows_g

def measure(folder,check):
    with patch.object(windows_g,'Layout',shapes):
        obj=windows_g.compare(folder)
    assert obj['plotted_shapes']==2448
    save(folder/'apertures.json',obj,check)
    print('windows_h.py',obj['plotted_shapes'],obj['counts'])

if __name__=='__main__':
    assert __debug__
    measure(Path(sys.argv[1]).resolve(),'--check'in sys.argv)
