"""Bound the straight tool path at each hole and intersect the measured panel proposals."""
import sys
from collections import defaultdict
from shapely.geometry import box,Point
from shapely.affinity import translate
from reconcile import *
sys.path.insert(0,str(L/'board-fit'))
import native
def solve(geo,check):
    plan=read(L/'fit/trial.json')
    proof=receipt()
    parts={b:native.footprints((BASE/b/(stem+'.kicad_pcb')).read_text()) for b,stem in BOARDS.items()}
    rows=[]
    for b,book in parts.items():
        assert set(book)==set(geo[b]['parts'])
        for r,f in sorted(book.items()):
            if not re.fullmatch('H[1-6]',r):continue
            disk=Point(f['at'])
            nearest=min((disk.distance(box(*q['yard'])),n) for n,q in book.items()if n!=r and q['yard'])
            above=None
            if b=='power':
                overlay=translate(disk,xoff=plan[b][0]-plan['main'][0],yoff=plan[b][1]-plan['main'][1])
                edge=native.load_board(BASE/'main/Main_B.kicad_pcb').edge
                # A solid projection is intentionally conservative at a coaxial mounting hole.
                above=round(overlay.distance(edge),5)
            rows.append(dict(board=b,hole=r,x_mm=f['at'][0],y_mm=f['at'][1],nearest_courtyard=nearest[1],
                 radial_room_mm=round(nearest[0],5),space_after_3p45_mm=round(nearest[0]-3.45,5),
                 to_main_projection_mm=above if above is not None else '',check='Seat Power first' if above is not None and above<=3.45 else 'Check hardware and approach'))
    assert len(rows)==14
    p=read(L/'panel-space/evidence/panel.json')
    combos=defaultdict(list)
    for r,sign,x,y,op,wall,hits,plug,knob,low,high in p['rows']:
        assert high>=low
        combos[x,y,op].append((r,sign,wall,high))
    assert len(combos)==354 and all(len(v)==6 for v in combos.values())
    candidates=[]
    for (x,y,op),values in sorted(combos.items()):
        rear=[t for t in values if t[1]==1]
        assert sorted(q[0]for q in rear)==[6,9,12]
        ceiling=max(z[3] for z in rear)
        margin=min(z[2] for z in rear)
        candidates.append(dict(x=x,y=y,operator=op,required_height_mm=ceiling,min_wall_mm=margin,
             rear_all=ceiling<=117 and margin>=0,front_all=all(t[3]<=117 and t[2]>=0 for t in values if t[1]==-1)))
    passed=[q for q in candidates if q['rear_all']]
    assert not any(q['front_all']for q in candidates)
    print('Panel options',len(candidates),len(passed),passed[:1],passed[-1:])
    by=defaultdict(list)
    for q in passed:by[(q['x'],q['operator'])].append(q['y'])
    spans=[dict(x=x,operator=side,min_y=min(ys),max_y=max(ys),positions=len(ys))for (x,side),ys in by.items()]
    assert all(d['max_y']-d['min_y']+1==d['positions'] for d in spans)
    put('tool.csv',rows,check)
    put('panel.csv',candidates,check)
    print('Tool nearest',[(b,min((r['radial_room_mm'],r['hole'],r['nearest_courtyard'])for r in rows if r['board']==b))for b in BOARDS])
    print('Overhead',[(r['hole'],r['to_main_projection_mm'])for r in rows if r['board']=='power'])
    result=dict(positions=len(combos),rear=len(passed),front=0,spans=spans,aspirational_height_mm=117,holes=len(rows),
      hardware_verified=False,release=False,source=digest(L/'panel-space/evidence/panel.json'))
    write('access.json',result,check)
if __name__=='__main__':solve(read(Path(sys.argv[1])),sys.argv[2]=='--check')
