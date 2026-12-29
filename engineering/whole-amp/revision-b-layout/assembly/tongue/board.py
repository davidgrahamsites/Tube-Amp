"""Add the mated control tongue to a separate, unrated KiCad trial. Run KiCad DRC afterwards."""
from design import *
from route import OUT,VIA,DRILL
from pattern import pattern,stack
from pcb import tag,text,k,wx,vec,label,xy
from references import digest
def strip(board):
    for j,(a,b)in enumerate(zip(contour(),contour()[1:])):
        t=k.PCB_SHAPE(board)
        t.SetShape(k.SHAPE_T_SEGMENT)
        t.SetStart(vec(*a));t.SetEnd(vec(*b));t.SetLayer(k.Edge_Cuts);t.SetWidth(k.FromMM(.05))
        t.SetUuid(tag('bladeEdge'+str(j)));board.Add(t)
def fit(board,nets):
    fp=k.FootprintLoad(str(LIB),PART)
    assert fp
    fp.SetFPID(k.LIB_ID('Renegade_P1',PART))
    fp.SetReference(ENTRY);fp.SetValue('PANEL CONTACTS')
    fp.SetUuid(tag(ENTRY))
    board.Add(fp);fp.SetPosition(vec(AXIS,Y))
    fp.Value().SetVisible(False)
    label(fp.Reference(),'F',AXIS,Y+20,0,1.65,.24,1.44)
    for i,g in enumerate(fp.GraphicalItems()):g.SetUuid(tag(ENTRY+'art'+str(i)))
    for i,g in enumerate(fp.GetFields()):g.SetUuid(tag(ENTRY+'field'+str(i)))
    for pad in fp.Pads():
        n=pad.GetNumber()
        desc=contacts()[n]
        assert pad.IsOnLayer(board.GetLayerID(desc['layer'])) and pad.IsOnLayer(k.F_Cu)!=pad.IsOnLayer(k.B_Cu),n
        assert math.dist(desc['center'],xy(pad.GetPosition()))<.0001
        pad.SetUuid(tag(ENTRY+n));pad.SetNet(nets[desc['net']])
    text(board,'PANEL   /   J901',AXIS,Y+23.55,'F',1.35,.21,0,1.1)
    text(board,'KEY',SLOT,Y+12.,'F',1.0,.16)
    text(board,'A1',AXIS+10.5,Y+16.,'F',1.04,.16)
    text(board,'B1',AXIS+10.5,Y+18.8,'B',1.04,.16)
    text(board,'P1   /   REVIEW ONLY',AXIS,Y+26.8,'B',1.35,.21,0,1.06)
    text(board,'NO POWER',AXIS,Y+30.7,'B',1.52,.23,0,1.28)
    text(board,'RENEGADE',AXIS,Y+58.,'F',3.65,.57,90,3.38)
    text(board,'ANALOG CONTROLS',AXIS+4.3,Y+58.,'F',1.12,.19,90,1.04)
def via(board,net,point,name):
    t=k.PCB_VIA(board)
    t.SetViaType(k.VIATYPE_THROUGH);t.SetPosition(vec(*point))
    t.SetLayerPair(k.F_Cu,k.B_Cu)
    t.SetWidth(k.FromMM(VIA));t.SetDrill(k.FromMM(DRILL))
    t.SetNet(net);t.SetUuid(tag('MainVia'+name));board.Add(t)
def trace(board,net,side,pts,width,name):
    layer=board.GetLayerID(side)
    assert layer>=0
    for i,(a,b)in enumerate(zip(pts,pts[1:])):
        t=k.PCB_TRACK(board)
        t.SetStart(vec(*a));t.SetEnd(vec(*b));t.SetLayer(layer)
        t.SetWidth(k.FromMM(width));t.SetNet(net);t.SetUuid(tag('MainPath'+name+str(i)))
        board.Add(t)
def join(board,r,nets):
    same_face={p['pin'] for p in r['routes'] if p['layer']==r['contacts'][p['pin']]['layer']}
    for finger,p in r['contacts'].items():
        net=nets[p['net']]
        if finger not in same_face:via(board,net,p['via'],finger)
        trace(board,net,p['layer'],p['stub'],.48,'finger'+finger+'-')
    targets={p['target']:pin for pin,p in destinations().items()}
    layers={path['pin']:path['layer'] for path in r['routes']}
    for key,d in r['joins'].items():
        if d['net']in LOCAL_NETS or key in ('J1011.3','J1017.1'):continue
        pt=d['xy']
        ends=[]
        for t in board.GetTracks():
            if t.GetNetname()!=d['net']or isinstance(t,k.PCB_VIA):continue
            for test,move in [(t.GetStart,t.SetStart),(t.GetEnd,t.SetEnd)]:
                if math.dist(pt,xy(test()))<.16:
                    move(vec(*pt));ends.append(t.GetLayerName())
        if key in targets:ends.append(layers[targets[key]])
        assert ends,key
        if len(set(ends))>1 or len(ends)==1:via(board,nets[d['net']],pt,key)
    for path in r['routes']:
        trace(board,nets[path['net']],path['layer'],path['points'],path['width'],path['pin']+'-')
def extend_planes(board):
    # Keep the two reference planes on the two sides of the inner signal layers.
    for z in board.Zones():
        if z.GetZoneName() not in ('Ground 1','Ground 6'):continue
        poly=z.Outline().Outline(0)
        assert xy(poly.CPoint(0))==[1.3,1.3]and xy(poly.CPoint(1))==[396.7,1.3]
        row=[[L-4,1.3],[L+1.3,-4],[L+1.3,Y+10.6],[R-1.3,Y+10.6],[R-1.3,-4],[R+4,1.3]]
        for a,b in reversed(row):poly.Insert(1,vec(a,b))
def run():
    before=digest(MAIN)
    stack();pattern()
    r=json.loads(OUT.read_text())
    assert r['contacts']==contacts()and r['blade']==contour()
    b=k.LoadBoard(str(FILE));assert b.GetCopperLayerCount()==8
    nets={p['net']:b.FindNet(p['net'])for p in r['contacts'].values()}
    assert all(nets.values())
    for name,op in [('Strip',lambda:strip(b)),('Card',lambda:fit(b,nets)),('Joins',lambda:join(b,r,nets)),('Planes',lambda:extend_planes(b))]:
        print(name,flush=True);op()
    assert k.SaveBoard(str(FILE),b)
    assert before==digest(MAIN)
    print('Saved',FILE.stem,len(b.GetFootprints()),'footprints')
if __name__=='__main__':
    assert __debug__;app=wx.App(False);run()
