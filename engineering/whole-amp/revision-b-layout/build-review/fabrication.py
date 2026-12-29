"""Compare KiCad readback with the actual metric G85 drill streams from each disposable board."""
from collections import Counter,defaultdict
from math import hypot
from native_jobs import *
import re
def decode(p):
    tools={}
    lines=p.read_text().splitlines()
    assert 'G90' in lines and 'METRIC' in lines and 'M30' in lines
    plated='-NPTH.' not in p.name
    assert any(('FileFunction,Plated,'if plated else 'FileFunction,NonPlated,')in s for s in lines)
    for s in lines:
        tool=re.fullmatch(r'T(\d+)C([0-9.]+)',s)
        if tool:tools[int(tool[1])]=float(tool[2]);continue
        if re.fullmatch('T[0-9]+',s):d=tools[int(s[1:])];continue
        if s.startswith(';') or s in ['M48','M30','%','G90','G05','FMAT,2','METRIC','T0','G80','']:continue
        hit=re.fullmatch(r'X([-.0-9]+)Y([-.0-9]+)(?:G85X([-.0-9]+)Y([-.0-9]+))?',s)
        assert hit,(p,s)
        x,y=float(hit[1]),-float(hit[2])
        a,b=(float(hit[3]),-float(hit[4]))if hit[3]else(x,y)
        assert x==a or y==b
        yield [plated,(x+a)/2,(y+b)/2,abs(x-a)+d,abs(y-b)+d]
def compare(folder,q):
    hit=[a for p in sorted(folder.glob('*.drl'))for a in decode(p)]
    assert len(hit)==len(q['holes']),(len(hit),len(q['holes']))
    worst=[0,0]
    for ref,p,x,y,w,h in q['holes']:
        close=[i for i,(v,a,b,j,k)in enumerate(hit)if p==v and max(abs(a-x),abs(b-y))<=.000501 and max(abs(w-j),abs(h-k))<=.001001]
        assert len(close)==1,(ref,p,x,y,w,h,close,min(hit,key=lambda r:hypot(x-r[1],y-r[2])))
        _,a,b,j,k=hit.pop(close[0])
        worst=[max(worst[0],abs(x-a),abs(y-b)),max(worst[1],abs(w-j),abs(h-k))]
    assert not hit
    kinds=Counter(('PTH' if p else 'NPTH')+(' round'if w==h else ' slot')for r,p,x,y,w,h in q['holes'])
    return dict(hits=sum(kinds.values()),counts=dict(kinds),max_axis_error_mm=round(worst[0],7),max_size_error_mm=round(worst[1],7))
def constraints(b,q):
    d=read(BASE/b/(BOARDS[b]+'.kicad_pro'))
    classes=d['net_settings'];rules=d['board']['design_settings']
    assert not rules['drc_exclusions']and 'ignore'not in rules['rule_severities'].values()
    label={r['pattern']:r['netclass']for r in classes['netclass_patterns']}
    floor=rules['rules']['min_track_width']
    tracks=defaultdict(list)
    for n,z,w,k in q['tracks']:
        assert w>=floor
        tracks[n].append((z,w,k))
    nets=[dict(net=n,assigned=label.get(n,'Default'),segments=sum(k for z,w,k in r),
        narrowest_mm=min(w for z,w,k in r),widest_mm=max(w for z,w,k in r),layers=sorted({z for z,w,k in r}))for n,r in sorted(tracks.items())]
    return dict(floor_mm=floor,classes=len(classes['classes']),nets=nets,default_count=sum(n['assigned']=='Default'for n in nets))
