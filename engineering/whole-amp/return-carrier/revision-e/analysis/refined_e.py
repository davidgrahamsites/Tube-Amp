"""Capture the E 376 kHz half-all timestep comparison independently of the primary eight trials."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'timing'))
import installed as rec


def compare(work,check):
    root=rec.evidence('E')
    source=root/'drive-half-all-1-pulse.json'
    original=rec.read(source)
    fine=rec.capture(work,'E',('half-all','heavier',1,5))
    assert original['step_ns']==10 and original['fit']==fine['fit'] and original['pcb']==fine['pcb']
    a,b=[q['data']['switching']for q in [original,fine]]
    assert len(a['levels_Vpk'])==len(b['levels_Vpk'])==5
    fine['refinement']=dict(baseline=rec.sha(source),reader=rec.sha(Path(__file__)),
        margin_change_mV=(b['worst_V']-a['worst_V'])*1000,
        max_level_change_mV=max(abs(x-y)for x,y in zip(a['levels_Vpk'],b['levels_Vpk']))*1000)
    rec.issue(root/'drive-half-all-1-refined.json',fine,check)
    print(fine['refinement'])


if __name__=='__main__':
    assert __debug__
    compare(Path(sys.argv[1]),'--check'in sys.argv)
