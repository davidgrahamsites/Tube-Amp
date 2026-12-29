"""Read all existing routing segments that can affect the control corridor."""
from design import *
import wx,pcbnew as k
sys.path.insert(0,str(BASE/'geometry'))
from native import xy,mm
from references import digest
def capture():
    b=k.LoadBoard(str(MAIN))
    nets=[]
    for t in b.GetTracks():
        v=isinstance(t,k.PCB_VIA)
        x,y=xy(t.GetStart());u,w=xy(t.GetEnd())
        if min(y,w)>40:continue
        nets.append([t.GetNetname(),'*'if v else t.GetLayerName(),x,y,u,w,mm(t.GetWidth(k.F_Cu) if v else t.GetWidth())/2])
    entries=[]
    for z in b.Zones():
        if z.GetZoneName():
            entries.append([z.GetZoneName(),z.GetLayerName(),z.GetIsRuleArea()])
    record=dict(from_board=digest(MAIN),segments=sorted(nets),zones=entries)
    raw=json.dumps(record,sort_keys=True,separators=(',',':'))+'\n'
    path=DATA/'contact_input.json'
    if sys.argv[1:]==['--save']:path.write_text(raw)
    assert path.read_text()==raw
    print(len(nets),'segments and vias',entries[:4])
if __name__=='__main__':
    app=wx.App(False);capture()
