"""Generate the electrical P1 study in KiCad. No production outputs."""
from definition import *
import uuid,re,os,subprocess
import wx,pcbnew as k
sys.path.insert(0,str(BASE/'geometry'))
from native import extract,xy
from review import label,vec
from patterns import LIB,write
from references import digest
art=CAD/(KEY+'.kicad_pcb')
cli=os.environ.get('KICAD_CLI','/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')
def tag(name):return k.KIID(str(uuid.uuid5(uuid.NAMESPACE_DNS,'renegade.P1.'+str(name))))
def blank():
    src=(CAD/'Main_B.kicad_pcb').read_text()
    b=src[:src.index('\n\t(footprint ')]
    assert '(segment'in b or len(b)<9000
    assert '(segment' not in b and '(zone\n'not in b and '(gr_'not in b
    b=b.replace('Renegade  /  Main','Renegade  /  Control panel').replace('(rev "B1-T")','(rev "P1")')
    art.write_text(b+'\n)\n')
    p=json.loads((CAD/'Main_B.kicad_pro').read_text())
    p['meta']['filename']=KEY+'.kicad_pro'
    p['board']['design_settings']['drc_exclusions']=[]
    p['board']['design_settings']['rules'].update(min_text_height=1,min_text_thickness=.15)
    p['net_settings']['classes']=p['net_settings']['classes'][:1]
    p['net_settings']['netclass_patterns']=[]
    art.with_suffix('.kicad_pro').write_text(json.dumps(p,indent=2,ensure_ascii=False)+'\n')
    art.with_suffix('.kicad_dru').write_text('''(version 1)
(rule "Dry edge" (condition "A.NetName == 'DIRTY_OUT'") (constraint edge_clearance (min 2.5mm)))
(rule "Dry all layers" (condition "A.NetName == 'DIRTY_OUT' || B.NetName == 'DIRTY_OUT'") (constraint clearance (min 4.0mm)))
(rule "Dry external surface" (condition "A.NetName == 'DIRTY_OUT' || B.NetName == 'DIRTY_OUT'") (constraint creepage (min 4.0mm)))
''')
    return k.LoadBoard(str(art))
def outline(board):
    outline=EDGE
    for j,(a,b)in enumerate(zip(outline,outline[1:]+outline[:1])):
        line=k.PCB_SHAPE(board)
        line.SetShape(k.SHAPE_T_SEGMENT);line.SetLayer(k.Edge_Cuts)
        line.SetStart(vec(*a));line.SetEnd(vec(*b));line.SetWidth(k.FromMM(.05))
        line.SetUuid(tag('edge'+str(j)));board.Add(line)
def text(board,word,x,y,side='F',height=1.05,pen=.16,angle=0,width=.85):
    t=k.PCB_TEXT(board);t.SetText(word)
    label(t,side,x,y,angle,height,pen,width)
    t.SetUuid(tag(word+side+str(x)));board.Add(t)
def add(board,ref,q,nets):
    print("Place",ref,flush=True)
    key=q['package']
    fp=k.FootprintLoad(str(LIB),key)
    assert fp
    fp.SetFPID(k.LIB_ID('Renegade_P1',key))
    fp.SetUuid(tag(ref));fp.SetReference(ref);fp.SetValue(q['value'])
    fp.Value().SetVisible(False)
    board.Add(fp)
    fp.SetPosition(vec(*q['xy']))
    if q['back']:fp.Flip(fp.GetPosition(),k.FLIP_DIRECTION_TOP_BOTTOM)
    fp.SetOrientationDegrees(q['angle'])
    x,y=q['xy']
    for j,g in enumerate(fp.GraphicalItems()):g.SetUuid(tag(ref+'art'+str(j)))
    for j,g in enumerate(fp.GetFields()):g.SetUuid(tag(ref+'field'+str(j)))
    for pad in fp.Pads():
        n=pad.GetNumber();contact,=[p for p in q['pads']if p['pin']==n]
        pad.SetUuid(tag(ref+'pin'+n))
        assert math.dist(contact['xy'],xy(pad.GetPosition()))<.0001,(ref,n,contact['xy'],xy(pad.GetPosition()))
        if n:pad.SetNet(nets[contact['net']])
    if ref.startswith('RV'):
        yy=y-7 if y<25 else y+7
        label(fp.Reference(),'F',x+(-16 if ref=='RV7' else 16),yy,0,1.22,.2,1.04)
        text(board,q['role'].replace('DIRTY','DRIVE'),x+16,yy+(-2.35 if y<25 else 2.35))
        text(board,ref+'  /  '+q['value'],x,y,'B',1.13,.18,0,.92)
        for p in q['pads']:
            sx,sy=p['xy']
            text(board,p['pin'],sx,sy+(-2.75 if y<25 else -2.8),'B')
    elif ref=='J901':
        label(fp.Reference(),'B',x-3,y+6.67,0)
        text(board,'MAIN',x-13,y+6.67,'B')
        text(board,'KEY',x+KEY_OFFSET,y+6.67,'B')
    elif ref=='J902':
        label(fp.Reference(),'B',x-5.3,y+2,90)
        text(board,'WET',x-7.64,y+2,'B',angle=90)
    else:label(fp.Reference(),'F',x,y+3.35,0)
def connect(board,trial,nets):
    ids=[k.F_Cu,k.In1_Cu,k.In2_Cu,k.In3_Cu,k.In4_Cu,k.B_Cu]
    i=0
    for trace in trial['routes']:
        for a,b in zip(trace['points'],trace['points'][1:]):
            t=k.PCB_TRACK(board)
            t.SetStart(vec(*a));t.SetEnd(vec(*b));t.SetWidth(k.FromMM(trace['width']))
            t.SetLayer(ids[trace['layer']]);t.SetNet(nets[trace['net']]);t.SetUuid(tag('track'+str(i)))
            board.Add(t);i+=1
    for j in trial['reference_layers']:
        zone=k.ZONE(board)
        zone.SetLayer(ids[j]);zone.SetNet(nets['GND']);zone.SetZoneName('Signal ground '+str(j))
        zone.SetUuid(tag('plane'+str(j)))
        zone.SetLocalClearance(k.FromMM(.41))
        zone.SetMinThickness(k.FromMM(.36))
        zone.SetPadConnection(k.ZONE_CONNECTION_THT_THERMAL)
        zone.SetThermalReliefGap(k.FromMM(.45));zone.SetThermalReliefSpokeWidth(k.FromMM(.53))
        zone.SetIslandRemovalMode(k.ISLAND_REMOVAL_MODE_ALWAYS)
        contour=zone.Outline();contour.NewOutline()
        for x,y in [(2.9,1.25),(W-19.3,1.25),(W-9.75,4.75),(W-1.25,14.1),(W-1.25,H-2.9),(W-2.9,H-1.25),(6.9,H-1.25),(5.25,H-2.9),(5.25,30.98),(1.25,26.98),(1.25,2.9)]:
            contour.Append(vec(x,y))
        board.Add(zone)
def run():
    trial=json.loads((DATA/'panel.json').read_text())
    assert trial['parts']==design()
    write(trial['parts'])
    b=blank();outline(b)
    nets={}
    for name in sorted(set(p['net']for p in padlist(trial['parts']))-{''}):
        net=k.NETINFO_ITEM(b,name);b.Add(net);nets[name]=net
    for ref,q in trial['parts'].items():add(b,ref,q,nets)
    connect(b,trial,nets)
    text(b,'RENEGADE',20,43,'F',2.25,.37,0,1.92)
    text(b,'PANEL  /  P1',20,46.2)
    text(b,'REVIEW ONLY',138,6.3)
    text(b,'RENEGADE   /   P1   /   CONTROL PANEL',59,4.8,'B',1.42,.22,0,1.13)
    text(b,'HOLD   /   NO POWER',219,44,'B',1.4,.2,0,1.12)
    assert k.SaveBoard(str(art),b)
    print('Written panel',art,flush=True)
if __name__=='__main__':
    app=wx.App(False);run()
