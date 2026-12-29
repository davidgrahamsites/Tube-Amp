"""Distinguish local routes from longer detours on the same board. Keep all original endpoints."""
import ast
from math import hypot
from board import L,F
from hops import room

PREFERENCES=L/'routing/preferences.py'
LATCH=L.parent/'revision-b/drawings/pc_u5.py'


def across(d,net,a,b,radius):
    size=max(abs(v)for p in d.xy['outline']for v in p)
    return room(d,net,a,b,radius,2*size+1,F)


def check(boards,data):
    quiet,=[ast.literal_eval(z.value)for z in ast.parse(PREFERENCES.read_text()).body
            if isinstance(z,ast.Assign) and z.targets[0].id=='QUIET']
    entries=[]
    for key,d in boards.items():
        for p in data[key]['hops']:
            if not (p['simple'] and p['grade']=='process' and p['transfer_to']==F):continue
            net=p['net']
            a,b=p['xy_mm']
            radius=p['width_mm']/2
            full=across(d,net,a,b,radius)
            assert not any(p['continuous_room'].values())
            row=dict(net=net,on_board=full,quiet=net in quiet)
            if full:
                assert net=='FIVE_FB' and a[0]==b[0] and net in quiet
                assert not room(d,net,a,b,radius,11,F) and room(d,net,a,b,radius,12,F)
                # Reflect one end about each edge of the failed box. The shortest outside
                # excursion reaches a vertical edge. Leaving through either end costs more.
                row.update(last_blocked_mm=11,first_connected_mm=12,
                    lower_mm=round(hypot(2*11,abs(a[1]-b[1])),7))
            entries.append(row)
    d=boards['power']
    tap='R304.1'
    nodes={p.name:list(p.core.centroid.coords[0])for p in d.pads if p.net=='DB_CH'}
    ends={name:across(d,'DB_CH',a,nodes[tap],.15)for name,a in nodes.items()if name!=tap}
    return dict(cases=entries,front_only=dict(tap=tap,points=nodes,accessible=ends))
