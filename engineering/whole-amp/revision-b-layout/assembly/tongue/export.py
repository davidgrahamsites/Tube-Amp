"""Read the connected trial back from KiCad. Bind each contact to its panel stop and control."""
from design import *
from definition import Y as PANEL_Y,Z as PANEL_Z,SLOPE,KEY,ENDS,HEAD,rows,WET,DY,NOTCH_DEPTH,design
from pcb import wx,k
sys.path.insert(0,str(BASE/'view'))
from pack import prepare,read
from references import digest
from native import extract
def describe():
    info=extract('direct',FILE)
    base=original()
    fixed=set(base['parts'])-set(DISPLACED)
    assert fixed|{ENTRY}==set(info['parts'])
    assert info['layers']==8 and info['thickness']==1.6
    for name in fixed:
        p=info['parts'][name]
        for field in ('xy','angle','fp','back','pads','value','dnp'):
            assert p[field]==base['parts'][name][field],(name,field)
    labels={ref:k['legend'] for ref,k in info['parts'].items()}
    assert all(x[0] and x[5]>=1 and x[6]>=.15 for x in labels.values())
    card=info['parts'][ENTRY]
    fixed_m=read('models')
    items={v['ref']:v for v in fixed_m['places']if v['board']=='main'and v['ref']in fixed}
    items[ENTRY]=dict(key='',kind='land',file='',package=PART,mpn='Integral card edge',omit='Thirteen contacts on the board. Fit to the selective socket only. Verify keying, contact wipe, relative travel and plating.')
    rec=prepare('direct',info,dict(references=labels,file=FILE.name),items,fixed_m['models'],read('clearance')['sets']['main']['bodies'])
    rec['frame']=dict(floorX=432,pivotZ=148,pivotY=149,lift=.2,mainY=144.4,topZ=266,
                    panelX=X,panelY=PANEL_Y,panelZ=PANEL_Z,tilt=math.degrees(SLOPE))
    (DATA/'direct_board.json').write_text(json.dumps(rec,sort_keys=True,separators=(',',':'))+'\n')
    return info
def terminal_check(info):
    native=extract('panel',CAD/(KEY+'.kicad_pcb'))
    n_pins=lambda p:{q['pin']:q['net']for q in p['pads']if q['pin']}
    panel={ref:n_pins(v)for ref,v in native['parts'].items()}
    card=n_pins(info['parts'][ENTRY])
    assert card==panel['J901'] and set(card)==set(contacts())
    assert set(WET)==set(panel['J902'].values()) and not (set(WET)&set(card.values()))
    old=oldpads(original())
    table=[]
    for row in rows(ENDS):
        ref=row['control'];lug=row['alpha_lug']
        net=panel[ref][lug];assert row['current_net']==net
        previous=None
        if ref=='RV602':
            contact=['J902.'+row['slot']]
            assert panel['J902'][row['slot']]==net
        else:
            previous='J101'+ref[2:]+'.'+row['slot']
            assert old[previous]['net']==row['original_net']==net
            contact=[ENTRY+'.'+n for n,m in card.items()if m==net]
            if net in LOCAL_NETS:
                assert not contact
                assert not any(v['net']==net for f in info['parts'].values()for v in f['pads'])
                assert sum(net in v.values()for k,v in panel.items()if k.startswith('RV'))==2
            else:assert contact
        table.append(dict(control=ref,terminal=lug,function=row['function'],track=row['track'],net=net,
                          old=previous,join=contact or ['Panel copper']))
    assert len(table)==30 and len({v['old']for v in table if v['old']})==27
    return card,table
def placement_check(info):
    b=k.LoadBoard(str(FILE))
    c=b.FindFootprintByReference(ENTRY)
    m=k.LoadBoard(str(CAD/(KEY+'.kicad_pcb')))
    sock=m.FindFootprintByReference('J901')
    fitted={p.GetNumber():p for p in sock.Pads()}
    coords={}
    for p in c.Pads():
        pin=p.GetNumber()
        side='A' if p.IsOnLayer(k.F_Cu)else 'B'
        assert pin.startswith(side)and not(p.IsOnLayer(k.F_Cu)and p.IsOnLayer(k.B_Cu))
        other=fitted[pin]
        assert other.GetNetname()==p.GetNetname()and sock.GetLayer()==k.B_Cu
        x=432-k.ToMM(p.GetPosition().x)
        mate=X+k.ToMM(other.GetPosition().x)
        y=k.ToMM(other.GetPosition().y)
        assert abs(x-mate)<.00001 and (y<DY)==(side=='A')
        top=k.ToMM(p.GetPosition().y)-k.ToMM(p.GetSize().y)/2-Y
        assert abs(top-contacts()[pin]['inset'])<.00001
        coords[pin]=dict(x=rounded(x),y_offset=rounded(y-DY),inset=rounded(top),face=side,net=p.GetNetname())
    assert len(coords)==13
    raw=FILE.read_text()
    assert len(re.findall(r'\(type "copper"\)',raw))==8
    stack=raw[raw.index('(stackup'):raw.index('(copper_finish') if '(copper_finish'in raw else raw.index('(dielectric_constraints')]
    cores=re.findall(r'\(layer "(?:dielectric [0-9]|[a-zA-Z0-9]+\.Cu)"\s*\(type "[^"]+"\)\s*\(thickness ([0-9.]+)\)',stack)
    assert len(cores)==15 and abs(sum(map(float,cores))-1.6)<1e-6,cores
    return coords,cores
def export():
    info=describe()
    pinout,ends=terminal_check(info)
    line,stack=placement_check(info)
    record=dict(source=digest(MAIN),trial=digest(FILE),panel=digest(CAD/(KEY+'.kicad_pcb')),removed=DISPLACED,
              fixed_positions=len(info['parts'])-1,labels=len(info['parts']),control_map=ends,contacts=line,layers=stack,
              pass_through=sorted(set(pinout.values())-{'GND'}),local=sorted(LOCAL_NETS),release=False,
              notes='Checks nominal KiCad contact alignment and logical net identities. No production schematic, contact resistance or insertion evidence.')
    (DATA/'direct_identity.json').write_text(json.dumps(record,sort_keys=True,indent=2)+'\n')
    print('P1 readback',len(line),'contacts',len(ends),'controls',record['fixed_positions'],'retained positions',sum(map(float,stack)))
if __name__=='__main__':
    assert __debug__;app=wx.App(False);export()
