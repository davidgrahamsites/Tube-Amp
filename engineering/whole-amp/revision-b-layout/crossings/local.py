"""Use three local KiCad land patterns and the seven saved DC bias points for one crossover."""
from shapely import box
from board import F,L,read,digest,rounded
from hops import obstacles,conflicts

DONORS=(('0603','power','R220'),('0805','reverb','R630'),('1206','main','R907'))
WET=L/'evidence/loss-wet.json'
COPPER=L/'evidence/reverb-foil.json'
JUMPER='RC1206JR-070RL'
LIMIT_OHM=.05


def trial(donor,ref):
    row=donor.xy['parts'][ref]
    x,y,angle=row['origin']
    a,b,c,d=row['box']
    w,h=sorted([c-a,d-b])
    pitch=abs(row['pads'][1][2]-row['pads'][0][2])+abs(row['pads'][1][3]-row['pads'][0][3])
    key,=set(tuple(q[4:7])for q in row['pads'])
    across,along,r=key
    if angle==0:across,along=along,across
    else:assert abs(angle)==90
    assert abs((c+a)/2-x)+abs((b+d)/2-y)<1.e-6
    return [round(v,6)for v in (pitch,across,along,r,w,h)]


def compare(boards,case):
    d=boards['reverb']
    a,b=case['xy_mm']
    assert a[0]==b[0] and case['net']=='BIAS_E'
    x,y=a[0],(a[1]+b[1])/2
    items=list(obstacles(d,'BIAS_E'))
    above=box(*d.xy['parts']['Q632']['box'])
    data=[]
    for kind,key,ref in DONORS:
        pitch,width,height,r,w,h=trial(boards[key],ref)
        limits=box(x-w/2,y-h/2,x+w/2,y+h/2)
        space=[]
        for sign in (-1,1):
            shape=rounded('BIAS_E',F,kind,x,y+pitch*sign/2,width,height,r)
            space.append(conflicts(shape,items))
        court=sorted(k for k,v in d.xy['parts'].items()if limits.intersects(box(*v['box'])))
        data.append(dict(package=kind,source=ref,board=key,pitch_mm=pitch,pad_mm=[width,height,r],
                 box_mm=[round(v,6)for v in limits.bounds],occupied=court,center_mm=[x,y],
                 between_mm=round(pitch-height,6),simple_across_mm=round(pitch-height-.5,6),
                 Q632_intersection_mm2=round(above.intersection(limits).area,6),violations=space))
    return data


def electrical(d):
    p=read(WET)
    assert not p['hardware_verified'] and not p['release'] and len(p['rows'])==7
    assert p['inputs']['wet_cell.py']==digest(L/'heat/wet_cell.py')
    rows=[]
    for q in p['rows']:
        left=q['current_A']['R637']
        right=q['current_A']['R638']
        tot=left+right
        assert tot>0
        rows.append(dict(command_V=q['command_V'],R637_A=left,R638_A=right,emitter_A=tot,
                       drop_V=tot*LIMIT_OHM,loss_W=tot**2*LIMIT_OHM))
    trace=read(COPPER)
    assert trace['pcb_hash']==d.xy['pcb_hash'] and not trace['release']and not trace['hardware_verified']
    foil=trace['groups']['BIAS_E']
    assert not foil['allocated']and (foil['source'],foil['sink'])==('Q632.2','U631.2')
    a=foil['calculation_A']
    assert abs(foil['watts']-a*a*foil['mohm']/1000)<1.e-9
    return dict(commands=rows,part=JUMPER,assumed_max_ohm=LIMIT_OHM,
        copper_only=dict(probe_A=a,mohm=foil['mohm'],loss_W=foil['watts'],source=foil['source'],sink=foil['sink']),
        critical=max(rows,key=lambda p:p['emitter_A']),release=False,selected=False)
