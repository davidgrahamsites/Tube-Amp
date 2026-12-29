"""One alternate lower layout. All dimensions are millimeters. No hardware release."""
from inside import *
from envelopes import offset,swept,radial
from itertools import combinations

def form():
    # LRS terminal edge faces rear. Working box includes the manufacturer's +1 mm.
    p={k:FIXED[k] for k in HOT}
    p.update(
        tank=block((200,6,7),(149.5,60,36.5)),
        RCA=block((200,66,7),(149.5,40,36.5)),
        control=block((359,7,8),(CASE[1],CASE[0],CASE[2])),
        guard=block((357,94,6),(104,54,45)),
        fuse=block((393,69,61),(67.2,80,75.2)),
        canLow=block((403,8,147),(52,138.5,52)),
        canHigh=block((403,8,210),(52,138.5,52)),
        ac=block((119,113,6),(50,36,78)),
        bridge=block((157,126,96),(212,12,12)),
        left=block((157,126,84),(12,12,12)),
        right=block((357,126,51),(12,12,45)),
        feed=block((99,131,21),(12,12,254)),
        entry=block((111,131,21),(8,12,12)),
        branch=block((6,113,212),(86,36,50)),
        tap=block((92,131,231),(7,12,12)),
        dc=block((376,126,51),(10,12,224)))
    return p

joined={frozenset(k.split())for k in ('RCA tank','control guard','ac left','left bridge','right bridge','guard right','guard dc','feed entry','ac entry','branch tap','tap feed')}
def check(p,name,extra=0):
    # Treat the 3 mm axis movement as continuous by enlarging each test box in X and Z.
    s=CAB[name]['speaker']
    q={k:expand(v,extra) for k,v in p.items()}
    def driver(b):
        a=list(b)
        for i in [0,2]:
            a[i]-=3*extra
            a[i+3]+=3*extra
        return speaker_gap(a,s)
    body={a+'/'+b:boxes(q[a],q[b])for a,b in combinations(q,2)
          if frozenset((a,b)) not in joined and not(a in HOT and b in HOT)}
    body.update({k+'/speaker':driver(v) for k,v in q.items()if k not in HOT})
    body.update({k+'/edge':min(v[0],v[1],v[2],467-v[3],155-v[4],380-v[5])
                 for k,v in q.items()if k not in HOT})
    return dict(count=len(body),minimum=min(body.values()),below5={k:v for k,v in body.items()if v<5-1e-7},
                nearest=sorted(body.items(),key=lambda t:t[1])[:8])

def service(p):
    # Use a virtual 160 mm rear plane. Rear opening dimensions remain unknown.
    q={k:expand(b,1)for k,b in p.items()}
    moved={}
    for k in ['fuse','control','guard','ac','RCA','tank','branch']:
        s=swept(q[k],160)
        joined_now={'tank','RCA','ac'} if k in ('RCA','tank') else {'control','guard'} if k in ('guard','control') else {k}
        gaps={j:boxes(s,b)for j,b in q.items()if j not in joined_now and j not in ('left','right','entry','tap','dc','bridge')}
        moved[k]=min(gaps.values())
    pulled=offset(q['fuse'],(0,160,0))
    door=block((pulled[0]-40,pulled[1],pulled[2]),(40,82,77.2))
    # The earlier AC package overlapped the RCA pull. Recheck with the rotated bay.
    return dict(translation=160,gaps=moved,fuse_door_beyond_160=door[1]-160,
                RCA_overlap_if_ac_present=boxes(swept(q['RCA'],160),q['ac']),
                RCA_min_start_x_with_ac_installed=p['ac'][3]+7)

def install(p):
    # Two horizontal rows of provisional hot resistors. Account for a 52 mm bend pitch.
    R=[block((x-4,y-4,23),(8,8,44))for x,y in product((134,154),(124,138))]
    b=p['ac']
    pitch_margin=min(45-26-b[2],b[5]-45-26)
    edge=min(min(*(r[i]-b[i]for i in range(3)),*(b[i+3]-r[i+3]for i in range(3))) for r in R)
    gap=min(boxes(a,b)for a,b in combinations(R,2))
    screws=[round(l-t-w,5) for l,t,w in product((4.8,5.2),(1.9,2.1),(.4,.6))]
    def cover(body,other):
        return max(0,min(body[3],other[3])-max(body[0],other[0]))*max(0,min(body[4],other[4])-max(body[1],other[1]))
    lrs=p['control']
    return dict(ac_boxes=R,ac_gap=gap,ac_bent_pitch_end=pitch_margin,ac_min_edge=edge,
                M3_engagement=[min(screws),max(screws)],bare_overlap_fuse=cover(lrs,p['fuse'])/9800,
                guard_top_overlap=cover(lrs,p['guard'])/9800,
                rear_terminal_depth=p['guard'][4]-lrs[4],guard_top_gap=p['guard'][5]-lrs[5])

def review():
    p=form()
    tests={n:[check(p,n,i)for i in [0,1]]for n in CAB}
    heat={k:boxes(expand(p['control'],1),expand(p[k],1))for k in HOT+('ac','fuse','canLow','canHigh','branch')}
    # Worst point on cylinder axis for all three drivers lies at (267,187).
    radial_gap=radial(expand(p['control'],1),267,187,0)
    checks={}
    for n,row in CAB.items():
        a=[speaker_gap(expand(b,1),(267,187,*row['speaker'][2:]))for b in [p['control']]]
        checks[n]=min(a)
    pickup={k:boxes(expand(p['tank'],1),expand(p[k],1)) for k in HOT+('ac','control')}
    probes={}
    for side,x in [('left',200),('right',334.5)]:
        end=block((x,6,7),(15,60,36.5))
        probes[side]={k:boxes(expand(end,1),expand(p[k],1)) for k in ('T1','AUX','OT','Mable','control','ac')}
    service_data=service(p)
    opts=survey()
    kinds=[row[1] for n,d,h,rows in opts for row in rows]
    print({k:kinds.count(k)for k in set(kinds)})
    assert kinds.count('excluded')==56 and kinds.count('witness')==16
    assert all(row[0][1]==31 for n,d,h,rows in opts for row in rows if row[1]=='witness')
    from math import sqrt
    old=dict(ac=block((122,113,7),(78,36,50)),RCA=block((196,66,7),(149.5,40,36.5)),
             control=block((357,7,8),(98,100,31)),fuse=block((393,10,61),(67.2,80,75.2)))
    pilot=dict(plug_pull=boxes(swept(expand(old['RCA'],1),160),expand(old['ac'],1)),
               fuse_area=62*80/9800)
    assert pilot['plug_pull']==-6 and service_data['RCA_overlap_if_ac_present']==29
    surfaces=dict(right=467-p['control'][3]-1,left=pickup['control'],front=p['control'][1]-1,
            top_to_guard_at_terminal=install(p)['guard_top_gap']-2,
            top_to_fuse=heat['fuse'],rear_to_guard=install(p)['rear_terminal_depth']-2)
    assert surfaces['left']==7.5 and surfaces['right']==9
    cabinet={name:dict(tray_overlap=speaker_gap(p['tray'],r['speaker']),
        radial_relief_to5=5-radial(p['tray'],*r['speaker'][:3]),
        swept=speaker_gap(swept(p['tray'],170),r['speaker']),
        post_gap_to_tray=p['tray'][2]-r['speaker'][1]-105,
        shifted_adapter_gap=p['tray'][1]-r['speaker'][3],
        inherited={k:speaker_gap(v,r['speaker'])for k,v in p.items()if k in HOT})
            for name,r in CAB.items()}
    # Equivalent 12 mm ducts run from the existing transfer planes to the local guard.
    # Test both a shaft reaching the terminals and the assembled unit with fuse cassette out.
    cut=block((358,94,39),(100,13,90))
    tool={k:boxes(expand(v,1),expand(cut,1))for k,v in p.items()if k not in ('guard','control')}
    assert tool['fuse']<0 and all(v>=5 for k,v in tool.items()if k!='fuse')
    assert min(v['tray_overlap']for v in cabinet.values())<0
    assert abs(install(p)['bare_overlap_fuse']-64*38/9800)<1e-6
    assert min(tests['Cajun96'][1]['minimum'],tests['Cajun109'][1]['minimum'])==5
    out=dict(cabinet=cabinet,pilot=pilot,surfaces=surfaces,terminal_tool=cut,terminal_gaps=tool,parts=p,checks=tests,heat=heat,axis=radial_gap,speaker_gaps=checks,service=service_data,
             install=install(p),tank=pickup,ends=probes)
    print(json.dumps(out,indent=1))
    assert min(v['minimum']for n in ('Cajun96','Cajun109')for v in tests[n])>=5
    assert tests['Seventy80'][1]['minimum']<0
    assert min(heat[k]for k in HOT+('ac',))>=150
    assert min(service_data['gaps'].values())>=5 and service_data['RCA_overlap_if_ac_present']>=5
    assert install(p)['M3_engagement']==[2.1,2.9]
    return dict(units='mm',fabrication=False,hardware_verified=False,interior=opts,**out)

if __name__=='__main__':
    from hashlib import sha256
    r=review()
    r['sha256']={str(k.relative_to(REV)):sha256(k.read_bytes()).hexdigest()for k in
        (RECEIPT,REV/'fit/envelopes.py',HERE.parent/'evidence/fit.json',HERE/'inside.py',HERE/'trial.py')}
    result=HERE/'evidence/check.json'
    content=json.dumps(r,indent=1,allow_nan=False)+'\n'
    if sys.argv[1:]==['--record']:result.write_text(content)
    assert result.read_text()==content

