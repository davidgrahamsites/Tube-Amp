"""Compare straight, rear-facing, and converging panel tails in projection.

Enumerate routing at the solder joint. The proposed support and actual bend
space behind the panel need measurement. No board or wire length is assigned.
"""
import json
from itertools import combinations,product
from math import radians,sin,cos,dist
from panel_fit import E,point_line,line_line,check,LUG,W,H,CASE_R,load,sha256


def tails(prop,angle,length,wire_d,aim_error=0):
    # angle = 0 means parallel with the center lug.
    # angle = -30 continues the radial direction of both outer lugs.
    cfg=prop['parameters']
    mount=cfg['error']
    turn=radians(cfg['rotation'])
    parts=[]
    bodies=prop['pos']
    for k,lug,a,b in prop['segments']:
        tilt=cfg['angle']*(1 if bodies[k][1]>H/2 else -1)
        direction=radians(tilt+angle*(lug-2))
        c=[b[0]+length*cos(direction),b[1]+length*sin(direction)]
        delta=2*length*sin(radians(aim_error/2))
        spread=2*max(LUG,dist(c,bodies[k]))*sin(turn/2)
        parts.append((k,lug,b,c,wire_d/2+delta,spread))
    edge=min((min(z[0],z[1],W-z[0],H-z[1])-r-s-mount,k,i) for k,i,a,b,r,s in parts for z in (a,b))
    near=min((point_line(p,a,b)-r-s-2*mount-CASE_R,k,i,h)
             for k,i,a,b,r,s in parts for h,p in bodies.items() if h!=k)
    own=min((point_line(bodies[k],a,b)-r-CASE_R,k,i) for k,i,a,b,r,s in parts)
    separate=min((line_line(a,b,c,d)-r-q-(s+u+2*mount if k!=h else 0),k,i,h,j)
            for (k,i,a,b,r,s),(h,j,c,d,q,u) in combinations(parts,2))
    terminal=min((line_line(a,b,c,d)-r-cfg['width']/2-
                 (s+prop['rotation_loss_mm']+2*mount if k!=h else 0),k,i,h,j)
            for k,i,a,b,r,s in parts for h,j,c,d in prop['segments'] if (k,i)!=(h,j))
    least=min(edge[0],near[0],own[0],separate[0],terminal[0],prop['smallest_mm'])
    return dict(angle_deg=angle,length_mm=length,sleeve_mm=wire_d,aim_error_deg=aim_error,
                min_mm=least,edge=edge,adjacent_body=near,own_body=own,between_wires=separate,
                to_other_lug=terminal,wires=parts)


def run():
    study=E/'panel-fit.json'
    selected=load(study)['grid']['0-4']['best']
    assert selected==json.loads(json.dumps(check(24,23,5)))
    out=dict(hardware_verified=False,release=False,panel_sha256=sha256(study.read_bytes()).hexdigest(),
        assumptions='The first 6 mm after each lug are in the projected panel plane. The center tail extends straight. The others turn toward the middle at their solder joints. No separate wire bend or retention is qualified. All clearances include both full widths. The three connections of one control share one mounting error.',
        direct=[],sensitivity=[],geometric={})
    for slope in [-30,0,10,15,20,25,30]:
        a=tails(selected,slope,6,4)
        print('lead',slope,*(round(v,4) for v in (a['min_mm'],a['edge'][0],a['adjacent_body'][0],
              a['between_wires'][0],a['to_other_lug'][0])),flush=True)
        out['direct'].append(a)
    for width in (3,4,5):
        p=check(24,23,5,width=width)
        for length,aim,slope in product((4,6,8),(0,2,5),range(5,36,5)):
            a=tails(p,slope,length,width,aim)
            del a['wires']
            out['sensitivity'].append(a)
        results=[x for x in out['sensitivity'] if x['sleeve_mm']==width and x['length_mm']==6 and x['aim_error_deg']==5]
        print('angle',width,[(x['angle_deg'],round(x['min_mm'],4)) for x in results],flush=True)
        # Determine the radial extension before the simple envelope reaches zero.
        lo,hi=0.,6.
        assert check(24,23,5,lo,width)['smallest_mm']>0 and check(24,23,5,hi,width)['smallest_mm']<0
        for _ in range(20):
            mid=(lo+hi)*.5
            if check(24,23,5,mid,width)['smallest_mm']>0:lo=mid
            else:hi=mid
        out['geometric'][str(width)]=[lo,hi]
    assert len(out['sensitivity'])==189
    print(out['geometric'])
    (E/'panel-tails.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run()
