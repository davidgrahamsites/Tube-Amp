"""Write a separately held T05-G KiCad 10 project from checked poses and foil paths."""
from pathlib import Path
from unittest.mock import patch
import json,sys
from intent_g import HERE,D,NAME
from board_model_g import READ,W,H,Layout,pads
import native,tracks_t05 as tc,place
from native import k,engine,stack
TAG='T05-G'
SEQUENCE=[k.F_Cu,k.In1_Cu,k.In2_Cu,k.In3_Cu,k.In4_Cu,k.In5_Cu,k.In6_Cu,k.B_Cu]


def around():
    first=[(1.35,9.4),(9.4,9.4),(9.4,1.35),(W-9.4,1.35),(W-9.4,9.4),(W-1.35,9.4)]
    return first+[(W-x,H-y)for x,y in first]


class Copper(tc.Copper):
    def __init__(self,board,lookup):
        # Duplicate pad numbers at RPW corners form one land at each of pins 1, 4, 7, 10.
        self.b=board
        self.lookup=lookup
        self.ids=set()
        self.pins={}
    def add(self,thing,key):
        assert key not in self.ids,key
        self.ids.add(key)
        thing.SetUuid(native.stamp(TAG+'/'+key))
        self.b.Add(thing)
    def layers(self):
        rim=around()
        for level in (1,6):self.plane('GND',SEQUENCE[level],rim)
        self.plane('VP',SEQUENCE[4],rim)
        for z in self.b.Zones():
            if z.GetNetname().split('/')[-1]=='GND':
                z.SetMinThickness(k.FromMM(.425))
                z.SetLocalClearance(k.FromMM(.265))
        # Split only the power layer. Keep both ground planes continuous.
        self.plane('V3',SEQUENCE[3],[(1.35,9.4),(9.4,9.4),(9.4,1.35),(81.6,1.35),
            (81.6,10.1),(70.5,10.1),(70.5,23.3),(30.2,23.3),(27.7,25.8),(15.,25.8),(15.,40),(1.35,40)])
        self.plane('VA',SEQUENCE[3],[(1.35,40.5),(15.5,40.5),(15.5,26.3),(28.,26.3),
            (30.5,23.8),(48.,23.8),(48.,40),(66.5,40),(66.5,62.65),(9.4,62.65),(9.4,54.6),(1.35,54.6)])


def populate(board,folder,data):
    ref,pins,names=native.physical(folder)
    pos=data['positions']
    absolute={r:[place.OX+x,place.OY+y,a,*rest]for r,(x,y,a,*rest)in pos.items()}
    with patch.object(engine,'load_fp',native.loader(folder)):
        nets=engine.populate(board,TAG,ref,pins,absolute)
    book=Layout(folder)
    for fp in board.GetFootprints():
        r=fp.GetReference()
        for item in ref[r].findall('fields/field'):
            name=item.get('name')
            if fp.GetField(name) is None and not item.text:
                fp.SetField(name,'')
                fp.GetField(name).SetVisible(False)
        expected=sorted((n,x,y)for n,x,y,*_ in pads(pos[r],book.shapes[r]))
        actual=sorted((q.GetNumber(),round(q.GetPosition().x*1.e-6-place.OX,6),
            round(q.GetPosition().y*1.e-6-place.OY,6))for q in fp.Pads() if q.GetNumber() or r.startswith("H") and expected)
        assert len(expected)==len(actual),(r,len(expected),len(actual))
        for (n,x,y),(m,u,v)in zip(expected,actual):
            assert n==m and abs(x-u)+abs(y-v)<.00001,(r,pos[r],expected,actual)
    engine.edges(board,TAG,dict(outline=place.edge()))
    return {short:nets[name]for short,name in names.items()}


def build(folder,variant,legend):
    assert folder.name=='carrier-g' and D.parents[1]not in folder.parents
    assert READ(folder/'identity.json')['revision']==TAG
    assert variant in ('fixed','fan','routed','detail','fine')
    data=READ(folder/(variant+'.json'))
    board=k.BOARD()
    board.SetCopperLayerCount(8)
    project=folder/(NAME+'.kicad_pro')
    prefs=project.read_bytes()
    assert {p['pattern']for p in json.loads(prefs)['net_settings']['netclass_patterns']
        if p['netclass']=='Power'}=={'GND','VA','V3','VP','RAW'}
    c=Copper(board,populate(board,folder,data))
    c.layers()
    for n,x,y,d,h in data['vias']:c.via(n,x,y,d,h)
    for n,i,w,a,b in data['tracks']:c.path(n,w,tuple(a),tuple(b),layer=SEQUENCE[i])
    if legend:
        from legends_g import print_marks
        print_marks(board,folder)
    output=folder/(NAME+'.kicad_pcb')
    try:
        assert k.SaveBoard(str(output),board)
        stack.record(output,8)
    finally:project.write_bytes(prefs)
    print('native_g.py',variant,len(board.GetFootprints()),'parts',len(board.GetTracks()),
        'items',len(board.Zones()),'zones',board.GetCopperLayerCount(),'layers')


if __name__=='__main__':
    assert __debug__
    build(Path(sys.argv[1]).resolve(),sys.argv[2],'--marks' in sys.argv)
