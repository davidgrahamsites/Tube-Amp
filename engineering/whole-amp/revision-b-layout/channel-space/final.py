"""Freeze a small numerical receipt and per-pair comparisons, separate from the drawing."""
import csv
import io
import sys
import reader as src
import dimensions as d
from reader import D,v,p,reserve,readback,PLAN


def final():
    path=src.board_path('Seat')
    actual=src.board(path)
    hashes,exclusions=src.check_identity(path,actual,'Seat')
    assert hashes['.kicad_pcb']=='7c8d1b6e07e4ad4878d5c5103e7521cc573b3dd897fe6d162d468069976f0196'
    b,c,parts,front=actual
    geometry=reserve.summarize(actual,PLAN,src.load(src.INPUTS[0]))
    sweep,pairs=d.sweep(c,parts)
    base=src.board(src.SOURCE)
    assert p.sha(src.SOURCE)==src.load(src.B/'disk.json')['hashes']['.kicad_pcb']
    poses={}
    for name in p.REFS:
        def xy(items):
            q=v.pads(items)
            return [[q[k].key[2],q[k].key[3]] for k in (name+'.1',name+'.2')]
        old,new=xy(base[2]),xy(parts)
        poses[name]=dict(pin_xy=new,shift=[a-b for a,b in zip(new[0],old[0])])
    receipt=dict(method='Fixed pairs near five nets. Each adverse case contracts the guaranteed cut at each end and removes one combined edge allowance.',
        units='mm, except mm2 for areas',hashes=hashes,source=p.sha(src.SOURCE),
        references={str(q.relative_to(src.W)):p.sha(q)for q in [*src.SOURCES,d.MAIN]},
        release=False,hardware_verified=False,operation_authorized=False,
        placement=poses,tracks=src.track_data(parts),
        fixed=d.nearby(pairs),cases=sweep,projected=d.projections(base,actual),
        measurements=geometry,ground=readback.planes(parts,front,PLAN),
        exclusions=exclusions,heights=d.tray(front),support=d.choices(actual))
    return receipt,pairs


def run(write=False):
    q,pairs=final()
    out=io.StringIO()
    w=csv.DictWriter(out,fieldnames=list(pairs[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(pairs)
    dest=D/'pairs.csv'
    if write:dest.write_text(out.getvalue())
    assert dest.read_text()==out.getvalue()
    q['pair_list']=p.sha(dest)
    result=src.save(q,'seat.json',write)
    print('final.py',result['hashes']['.kicad_pcb'][:12],len(pairs),'pairs')
    for r in result['cases']:print(r)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--write'])
    run(bool(sys.argv[1:]))
