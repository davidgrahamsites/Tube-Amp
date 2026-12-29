"""Separate diode opens from shared barrel loss on the two high-voltage rails without copper pours."""
from shapely import Point,union_all


def paths(board,net,without='',omitted=None):
    pads=[p for p in board.pads()if p.net==net]
    vias=[v for v in board.vias if v.net==net]
    assert not any(z.net==net for z in board.zones)
    items=pads+vias
    holes=union_all([Point(p.x,p.y).buffer(p.drill/2)for p in items if p.drill])
    rows=[]
    for p in items:
        label=p.id if p in pads else 'via'
        layers=[[k]for k in p.layers]if label==without else [p.layers]
        for overlap in layers:
            rows.append((label if label!=without else 'isolated_ring',set(overlap),p.geom.difference(holes)))
    for t in board.tracks:
        if t.net==net and t is not omitted:rows.append(('',{t.layer},t.geom.difference(holes)))
    # A barrel joins its annuli. Loss of plating leaves each annulus on its own foil.
    adj=[set()for _ in rows]
    for j,(name,foil,geom)in enumerate(rows):
        for i,(_,other,shape)in enumerate(rows[:j]):
            if foil&other and shape.intersection(geom).area>1e-7:
                adj[i].add(j)
                adj[j].add(i)
    start='J1106.3'if net=='B_RAW'else 'J1106.5'
    pending=[next(i for i,row in enumerate(rows)if row[0]==start)]
    reached=set()
    while pending:
        j=pending.pop()
        if j in reached:continue
        reached.add(j)
        pending.extend(adj[j]-reached)
    found={rows[i][0] for i in reached}
    return sorted({p.id for p in pads if p.id!=without}-found)


def check(board):
    scenarios={}
    for net,pin in [('B_SCREEN','2'),('B_RAW','1')]:
        assert not paths(board,net)
        for ref in ('D510','D511'):
            location=ref+'.'+pin
            scenarios[location]=paths(board,net,location)
    return scenarios


def legs(board):
    by_rail={}
    for net,pin in [('B_SCREEN','2'),('B_RAW','1')]:
        contacts={'D510.'+pin,'D511.'+pin}
        branch=[]
        for t in board.tracks:
            if t.net!=net:continue
            lost=paths(board,net,omitted=t)
            branch.append(dict(start=t.start,end=t.end,layer=t.layer,lost=lost,both_diodes=contacts<=set(lost),
                both_bleed_tops={'R501.1','R546.1'}<=set(lost),both_can_tops={'C29.1','C30.1'}<=set(lost)))
        by_rail[net]=dict(traces=len(branch),shared=[q for q in branch if q['both_diodes']],
            shared_bleed_feed=[q for q in branch if q['both_bleed_tops']],
            loss_of_one_can=[q for q in branch if net=='B_RAW' and len({'C29.1','C30.1'}&set(q['lost']))==1])
    return by_rail
