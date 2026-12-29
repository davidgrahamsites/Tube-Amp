"""Measure geometry on three filled boards. Do not equate plane coverage with signal integrity."""
from collections import Counter
from shapely import LineString, Point, box, union_all
from sheet import L,read,planes,digest
from landmarks import changing,sheets,rules
from project_tracks import project

ENDPOINTS={
    'main':['INPUT','NFB_NODE','FX_FB','COIL_CH'],
    'power':['CLK_CH','CLK_REV','DB_CH','RESET_N','STOP_GATE','BRK_SHDN','B_SCREEN'],
    'reverb':['REC_IN','MIX_OUT','WET_AC','WET_PWM','SUM_INV']}
COUNTS={'main':519,'power':810,'reverb':417}

def boundaries(b,p,tag):
    bynet,d=rules(tag)
    check={}
    for name in ENDPOINTS[tag]:
        if name not in bynet:continue
        pads=[v for v in b.pads()if v.net==name]
        gaps=[dict(pin=f'{v.ref}.{v.number}',point=[v.x,v.y],sheet=n,gap=v.geom.distance(g))
              for v in pads for n,g in p.items()if n in v.layers]
        if not gaps:continue
        check[name]=dict(required=bynet[name],minimum=min(r['gap']for r in gaps),distances=gaps)
        assert check[name]['minimum']>=bynet[name]-.001
    return check,d

def controls():
    # No pad or via. These rectangles isolate the checker from board specific rules.
    from shapely import get_parts
    plain=box(0,0,20,15)
    island=plain.difference(box(7,-1,9,16))
    neck=plain.difference(box(7,.3,9,16))
    assert len(get_parts(plain))==len(get_parts(neck))==1
    assert len(get_parts(island))==len(get_parts(neck.buffer(-.25)))==2
    line=LineString([(1,10),(16,10)])
    assert line.difference(plain).length==0 and line.difference(neck).length==2
    return dict(separate=True,narrow=True,crossing=True)

def evaluate(k):
    b,h=read(k)
    plates=planes(b)
    current=sheets(b,plates)
    via=list(changing(b,plates))
    assert len(via)==dict(main=6,power=31,reverb=0)[k]
    spans=list(project(b,plates))
    count=sum(v['runs']for v in spans)
    assert count==sum(v.net!='GND'for v in b.tracks)==COUNTS[k]
    assert {v['net']for v in spans}=={v.net for v in b.tracks if v.net!='GND'}
    check,rulefile=boundaries(b,plates,k)
    for n in ENDPOINTS[k]:
        assert any(t['net']==n for t in spans)
    c=Counter()
    if k=='power':
        screen=union_all([t.geom for t in b.tracks if t.net=='B_SCREEN'and t.layer=='In1.Cu'])
        c=Counter(t.net for t in b.tracks if t.net!='B_SCREEN' and screen.intersects(t.geom))
        assert set(c)=={'GND','B_RAW','SCREEN_LIMITED','B_PRE'}
    zpos={layer.name:layer.z_mm for layer in b.stackup.copper}
    gaps={layer:round(abs(zpos['F.Cu']-zpos[layer])-.0525,6)for layer in plates}
    return dict(hash=h,rule_file=rulefile,stack=zpos,front_spacing=gaps,trial=False,
                contacts=current,reference_changes=via,count=count,traces=spans,bounds=check,
                B_SCREEN_intersections=c,selection=ENDPOINTS[k])

def study():
    from sheet import version
    return dict(inputs=version(),boards={k:evaluate(k)for k in COUNTS},controls=controls(),
                physical=False,issue=False,modification=False)

if __name__=='__main__':
    from sheet import E
    import sys,json
    if not __debug__:raise SystemExit('Keep Python checks enabled')
    d=study()
    for k,a in d['boards'].items():
        print(k,a['count'],len(a['reference_changes']),[(n,v['minimum'])for n,v in a['bounds'].items()])
    name=E/'screen.json'
    text=json.dumps(d,sort_keys=True,indent=1,allow_nan=False)+'\n'
    if sys.argv[1:]==['--save']:name.write_text(text)
    assert name.read_text()==text
