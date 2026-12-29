"""Map extra T05 positions onto the two occupied sides of K. No layout edits."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from boundary import D,E,T,get,rows
from hashlib import sha256

def midpoint(r):
    return ((r[0]+r[2])/2,(r[1]+r[3])/2)


def board():
    src=get(E/'footprints.json')
    seal=get(T/'revision-k/evidence/seal.json')
    assert src['board_sha256']==seal['files']['T05_Return.kicad_pcb']
    assert src['board_sha256']==sha256((T/'revision-k/board/T05_Return.kicad_pcb').read_bytes()).hexdigest()
    parts=src['parts']
    assert len(parts)==291 and all(v['courtyard'] for v in parts.values())
    assert len(src['via_boxes'])==501
    obstacles={'F':[],'B':[]}
    for name,item in parts.items():
        own=item['board_side']
        obstacles[own].append((name,item['rect']))
        other='F' if own=='B' else 'B'
        if name.startswith(('H','J')):
            obstacles[other].append((name,item['rect']))
        else:
            for drill in item['drills']:
                obstacles[other].append((name,drill))
    for side in obstacles:
        for i,box in enumerate(src['via_boxes']):
            obstacles[side].append(('via'+str(i+1),box))
    return parts,obstacles


def spaces(parts):
    ordered={r['reference']:r for r in rows(D/'driver.csv')}
    assert set(parts)<=set(ordered) and len(ordered)==334
    req={}
    def add(key,ref,anchor,job,bounds=None,side=None):
        if bounds is None:
            u,v,x,y=parts[ref]['rect']
            bounds=sorted((round(x-u,4),round(y-v,4)),reverse=True)
        assert key not in req and key not in parts
        refpart=parts[anchor]
        req[key]=dict(size=bounds,anchor=anchor,preferred=side or refpart['board_side'],job=job,
                owner='T05' if key in ordered else 'T06')
    # These spaces bound package courtyards. They do not define lands or pin order.
    add('U30',None,'U10','detector',[6.8,4.4])
    add('U29','U3','R141','override')
    add('Q12',None,'R187','RUN clamp',[4.6,4.0])
    add('R282',None,'U10','4.70 ohm',[3.8,2.3])
    add('C160','C124','U10','detector bypass')
    add('C151','C124','R141','override bypass')
    for i in range(152,160):add('C'+str(i),'C33','R35','ramp')
    for i,target in [(283,'U10'),(284,'R187'),(285,'U10')]:
        add('R'+str(i),'R35',target,'detector')
    add('R274','R9','R9','FAULTZ')
    for n in range(275,282):add('R'+str(n),'R35','R37','OV5')
    for k in range(221,229):add('R'+str(k),'R3' if k==221 else 'R35','R141','override')
    for k in (271,272,273):add('R'+str(k),'R35','R9' if k==272 else 'R141','override')
    for k in range(229,259):add('R'+str(k),'R158','U10','LED')
    assert set(k for k,v in req.items()if v['owner']=='T05')==set(ordered)-set(parts)
    assert sum(v['owner']=='T06'for v in req.values())==23
    return req
