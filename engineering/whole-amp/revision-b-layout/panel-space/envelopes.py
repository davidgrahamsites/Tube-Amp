"""Bound the 25 Main connectors, their neighbors and the first bend at the eight panel headers."""
from math import sqrt
from inputs import *
TRAY=n.D/'review.json'
OUT=E/'mating.json'
CONTROLS=E/'parts.json'


def shapes(cfg,parts,pins,data):
    dx,dy,z=cfg['main']
    defs=read(cap.SOCKET)
    dims=cap.a.PK['gmstb']
    header=dims['header_depth']
    seated=header+dims['plug_axis']-defs['nose']
    assert abs(seated-21.9)<1.e-6 and header==12
    spec=read(mf.SRC)
    height=mf.height(spec,cfg,read(n.SHELL))
    assert height['stress_mated']==17.89
    docks={}
    neighbors={}
    for name,p in sorted(pins.items()):
        part=parts[name]
        heights={}
        if name in data:
            kind='MF4'
            shape=box(*data[name]['bounds']['stress'])
            high=height['stress_mated']
            arrow=[0,0]
        elif 'XH_' in part['name']:
            kind='XH'
            high=defs['XH']
            shape=box(*part['yard'])
            arrow=[0,0]
        else:
            kind='GMSTB'
            high=seated
            arrow,shape=physical(p,part,defs['short_side'],defs['split_test'])
            assert 'GMSTBVA'in part['name']or re.search(r'G[26]_S',part['name'])
            for tag,item in parts.items():
                if not item['body'] or name==tag:continue
                contact=box(*item['body']).intersection(shape)
                if contact.area<1.e-7:continue
                assert tag not in pins
                level=tag if tag in defs['height']else 'chip' if 'Resistor_SMD:'in item['name']else 'axial'
                assert level==tag or tag.startswith('R')
                top=defs['height'][level][0]
                heights[tag]=dict(kind=level,above_board=top,margin=q(header-top),xy_area=q(contact.area))
            if heights:neighbors[name]=heights
        shape=translate(shape,dx,dy)
        docks[name]=dict(kind=kind,shape=xy(shape.bounds),height=q(high),axis=arrow,
            cap_z=q(z+high),pins={k:xy([a+dx,b+dy])for k,(a,b)in p.items()})
    tray=read(TRAY)['tray']
    inside=Polygon(tray['inside'])
    pair=min((q(box(*a['shape']).distance(box(*b['shape']))),u,v)
        for (u,a),(v,b)in combinations(docks.items(),2))
    assert all(inside.covers(box(*a['shape'])) for a in docks.values())
    wall=min((q(box(*a['shape']).distance(inside.boundary)),k)for k,a in docks.items())
    sink=min((q(box(*a['shape']).distance(box(*b))),k,tag)for k,a in docks.items()
              for tag,b in tray['blocks'].items())
    assert all(x[0]>0 for x in (pair,wall,sink)),(pair,wall,sink)
    return dict(docks=docks,neighbors=neighbors,pair=pair,wall=wall,sink=sink,mf=height)


def wire_trials(group,cfg):
    spec=read(mf.SRC)
    diameter=spec['terminal']['max_OD']
    bare=spec['terminal']['T']
    start=group['mf']['stress_mated']+cfg['main'][2]
    tray=read(TRAY)['tray']
    inside=Polygon(tray['inside'])
    assert diameter==1.85 and bare==12.7
    lead=mf.pattern(spec['header'])[0][:3]
    # Project each quarter circle on the tray. Add a 2 mm straight exit along its tangent.
    results=[]
    for r in spec['trial']['turn_radius']:
        for sign in [-1,1]:
            for straight in (0.,2.):
                delta=sign*(r+straight)/sqrt(2)
                pitch=mf.wire(lead,diameter,r,(sign,sign))
                high=q(start+bare+r+diameter/2)
                lines={}
                margin=[]
                for k,row in group['docks'].items():
                    if row['kind']!='MF4':continue
                    for i in '123':
                        point=row['pins'][i]
                        tip=xy([p+delta for p in point])
                        geom=LineString([point,tip])
                        lines[k+'.'+i]=geom
                        margin.append((q(min(tip[1],point[1])-tray['wall']-diameter/2),k+'.'+i))
                        if margin[-1][0]>0:
                            assert inside.covers(geom.buffer(diameter/2))
                assert len(lines)==24
                gap,one,two=min((q(a.distance(b)-diameter),i,j) for (i,a),(j,b)in combinations(lines.items(),2))
                assert gap>0
                results.append(dict(radius=r,sign=sign,straight=straight,cap_z=high,
                    outer=q(high+cfg['top_reserve']+tray['wall']),wall=min(margin),
                    nearest=[gap,one,two],plane_gap=pitch['edge_gap'],
                    lines={k:[xy(p)for p in g.coords]for k,g in lines.items()}))
    return results


def measure():
    study,cfg,shell=frame()
    path,board,pins=native()
    data=headers(path,board['parts'],pins)
    group=shapes(cfg,board['parts'],pins,data)
    tests=wire_trials(group,cfg)
    assert all(row['margin']>0 for item in group['neighbors'].values()for row in item.values())
    assert min((r['close'][0],k,r['close'][1])for k,r in data.items())==(1.275,'J1017','C15')
    assert [sum(v['kind']==k for v in group['docks'].values())for k in ['MF4','GMSTB','XH']]==[8,13,4]
    sources={**source(),**{str(k.relative_to(n.W.parent)):sha(k) for k in [Path(__file__),TRAY,n.D/'inputs.json']}}
    return dict(source=sources,board=board['hash'],units='mm',headers=data,group=group,wire_trials=tests,**HOLD)


def write(path,result):
    text=json.dumps(result,indent=1,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n'
    if '--check'not in sys.argv:path.write_text(text)
    assert text==path.read_text()


if __name__=='__main__':
    assert __debug__
    r=measure()
    write(OUT,r)
    g=r['group']
    print('envelopes.py',g['wall'],g['pair'],g['sink'])
    for a in r['wire_trials']:
        if a['straight']==2:print(a['sign'],a['radius'],a['nearest'],a['wall'],a['outer'])
