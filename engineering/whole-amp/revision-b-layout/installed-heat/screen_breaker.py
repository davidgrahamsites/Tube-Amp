"""Read changed protection paths early. Check the 0.25 A resistance limits on the fitted board."""
from pathlib import Path
import sys,json,hashlib
L=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(L/p)for p in ['spread/factory','mating/factory','current']]
from spread_transfer import update
from adapter import load_board,finish,version
A=L/'evidence'
E=Path(__file__).resolve().parent/'evidence'
OLD=L/'boards-review/power/PowerControl_B.kicad_pcb'
PC=L/'power-fit/evidence/project.json'
P=L/'mated-review/power/PowerControl_B.kicad_pcb'
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
read=lambda f:json.loads(f.read_bytes())
assert __debug__ and sha(P)==read(PC)['readback']['board_hash']
a,b=map(load_board,(OLD,P))
src=read(A/'power-branches.json')['groups']
out={}
for k in ('BRK_OUT','U5_FEED_MID','U5_FILTERED_IN'):
    q=src[k]
    assert q['amp']==.25 and q['budget_mohm']==25.
    out[k]={}
    for kind,pcb in [('trial',b),('control',a)]:
        for h in [q['cell_mm'],.05]:
            row=update(pcb,finish(pcb),k,dict(q,cell_mm=h))
            out[k][f'{kind}-{h}']=row
            print('screen_breaker.py',k,kind,h,row['worst_mohm'],row['within_copper_budget'],flush=True)
data=dict(source=sha(A/'power-branches.json'),trial=sha(P),control=sha(OLD),reader=sha(Path(__file__)),
    revision=version(),paths=out,hardware_verified=False,release=False,operation_authorized=False)
report=E/'breaker.json'
if '--check'not in sys.argv:report.write_text(json.dumps(data,sort_keys=True,indent=1,allow_nan=False)+'\n')
assert read(report)==data
