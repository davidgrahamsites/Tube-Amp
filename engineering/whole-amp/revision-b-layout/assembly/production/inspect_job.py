"""Replot board trials and retain only inspection receipts. Run without optimization."""
import importlib.metadata as version
import hashlib,sys,tempfile,json
from pathlib import Path
from plot import REVIEW,EVIDENCE,work
from transfer import VIEWS,P1,coordinates,drills,layers
from loopviz.io.base import load_board
from lands import planar,lead_shapes,chips
import films,landing,panel_check,legend

def inspect(path,tmp):
    name=path.stem
    before=hashlib.sha256(path.read_bytes()).hexdigest()
    target=tmp/name
    count=work(path,target)
    card=load_board(path)
    row=dict(board=before,files=layers(target,card,count),placement=coordinates(target,card),
            holes=drills(target,card,count),lands=planar(card,path),shapes=lead_shapes(target,card),
            caps=chips(card,VIEWS[name]),sides={},proof=legend.proof(path,target,tmp))
    for side in 'FB':
        row['sides'][side]=films.openings(target,side,list(card.pads()),card.vias)
        proof=row['proof']['pages'][side]
        assert not (proof['under_015'] or proof['thin']),(name,side,proof['under_015'][:1])
    if name=='Panel_P1':row['J902']=panel_check.check(path,target,tmp)
    if name=='Reverb_B':row['R605']=landing.compare(path,target,tmp)
    assert hashlib.sha256(path.read_bytes()).hexdigest()==before
    print(name,count,row['placement']['records'],row['lands']['minimum_ring'],len(row['caps']),flush=True)
    return row

def review():
    assert set(p.stem for p in REVIEW.glob('*.kicad_pcb'))==set(VIEWS)
    with tempfile.TemporaryDirectory()as folder:
        rows={name:inspect(REVIEW/(name+'.kicad_pcb'),Path(folder))for name in VIEWS}
    live=[rows[n]for n in P1]
    assert all(not q['lands']['below_0254']for q in live)
    assert all(not q['lands']['smd_below_02']for q in rows.values())
    assert sum(q['placement']['records']for q in live)==436
    assert sum(q['placement']['by_type']['pin']for q in live)==317
    assert sum(len(q['caps']) for q in live)==26
    assert all(not any(x[k] for k in ['outside','via_paste','via_mask'])for q in rows.values()for x in q['sides'].values())
    return dict(p1=P1,files=rows,software={k:version.version(k)for k in ('gerbonara','shapely','numpy')},
        scope='Nominal CAD, placement, IPC record counts, drilled geometry, independent plot readback and temporary print proofs. No supplier or bench sign-off.',
        release=False)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--save'])
    body=json.dumps(review(),sort_keys=True,indent=1,ensure_ascii=False)+'\n'
    location=EVIDENCE/'production.json'
    if '--save' in sys.argv:location.write_text(body)
    assert location.read_text()==body
