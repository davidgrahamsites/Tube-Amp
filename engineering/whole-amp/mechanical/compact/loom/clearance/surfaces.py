"""Translate cabinet and connector evidence to wire corridors. Use millimeters."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
LOOM=HERE.parent
sys.path.insert(0,str(LOOM))
from pin_routes import setup,collect,read,E
from geometry import transform
from sources import inputs
from component_fit import valves
from top_checks import selector


def relief(p,data):
    boards=p['boards']
    # Keep 22 mm for the Main and Power board bodies. Add the tall components.
    # Over 22 mm remains a placement and assembly hold. Cover every Main
    # capacitor at 30.9 except the small ceramics. Keep the volume under J1109.
    power=boards['Power']
    heavy=[*power['cans'].values(),*power['film'].values(),power['ports']['J1109']]
    p['pieces']['Power']=[b[:5]+[346.725] for b in power['physical'][:4]]+heavy
    tube=valves(p,data)['parts']
    for k in ('V12','V34'):
        ends=[t['face_z']+t['socket_stack'] for t in tube.values() if t['group']==k]
        assert len(ends)==2 and all(abs(z-213.42)<1e-6 for z in ends)
        p['pieces'][k]=[p['boxes'][k][:5]+[round(max(ends),6)]]
        p['boxes'][k]=p['pieces'][k][0]
    p['pieces']['Main']=[[26,122.4,148,440,149,270]]
    p['pieces']['T05']=[[140,123,287,248,145.6,351]]
    p['pieces']['reverb']=[[360,69,106,460,95.6,184]]
    shell=selector(p,data)['parts']
    s=shell['front']
    # Keep the handle and front guard. Use only the stage sides for exits.
    p['pieces']['selector']=[shell['stages'],s[:4]+[131,s[5]]]
    p['boxes']['selector']=shell['stages']
    for board,orig in [('Main','main'),('Power','power'),('reverb','reverb')]:
        for key,u in data['parts'][orig]['parts'].items():
            if not (key.startswith('C') and 'SMD' not in u['part']):continue
            if orig=='power' and (key in power['cans']or key in power['film']):continue
            x,y,a,b=u['yard']
            t=boards[board]
            box=transform(t['origin'],t['axes'],[x,y,0,a,b,30.9])
            p['pieces'][board].append(box)


def split(p,pairs):
    # Space for an insulated J1102 fan-out at the top of the mated connector.
    p['pieces']['split']=[[333.,27.,346.725,356.,45.,355.5]]
    for name,idx,side in [('mrail',0,[337,45,348.8,350,45,355.5]),
                          ('rrail',0,[356,32,348.8,356,43,355.5]),
                          ('t05drv',1,[333,30,348.8,333,43,355.5])]:
        target=pairs['links'][name]['sides'][idx]
        assert target['port']=='J1102' and target['host']=='Power'
        assert target['pins']==([1,2] if idx==1 else [1,2,3])
        target.update(host='split',area=side)

def landings(pairs,data):
    # Remove a 7 mm service extension on all four edges of the older
    # stacked views. Leave the individual turn and pin map as separate tests.
    table=data['main']['group']['docks']
    for d in pairs['links'].values():
        for s in d['sides']:
            host,key=s['host'],s['port']
            b=list(s['area'])
            off=[]
            if host=='Main' and table[key]['kind']!='MF4':
                off=[0,2]
            if host=='Power' and key in data['power']['phoenix']:
                off=[0,1]
            for i in off:
                b[i]+=7.
                b[i+3]-=7.
            if host=='reverb' and key in ('JR1','JR5'):
                b[2]+=7.
            if key=='J1109':
                l,m,x,y=data['power']['J1109']['full_wire_xy']
                b[0],b[1],b[3],b[4]=l+6,m+8,x+6,y+8
            s['area']=b


def load_space():
    cfg,plan,tabs,slots=setup()
    original=collect(plan,tabs,slots)
    assert original==read(E/'branches.json'),'Repeat the parent pin check'
    data=inputs()
    relief(plan,data)
    pairs=collect(plan,tabs,slots)
    split(plan,pairs)
    landings(pairs,data)
    return cfg,plan,tabs,pairs['links']
