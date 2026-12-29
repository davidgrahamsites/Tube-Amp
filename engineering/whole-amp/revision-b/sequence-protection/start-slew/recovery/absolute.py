"""Isolate absolute tolerance changes on case 60. Compare device-law accuracy and solver status."""
import sys,json
from unittest.mock import patch
import replay,roots,refine

OPTIONS=(('1e-6','1e-11','1e-6'),('1e-6','1e-9','1e-9'))
if __name__=='__main__':
    lane=int(sys.argv[1])
    with patch.object(replay,'observe',roots.check_roots):
        r=refine.run(60,1.,OPTIONS[lane])
    (replay.E/f'absolute-{lane}.json').write_text(json.dumps(r,indent=1,allow_nan=False)+'\n')
