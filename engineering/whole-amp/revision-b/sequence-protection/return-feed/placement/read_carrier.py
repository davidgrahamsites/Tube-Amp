"""Read sealed T05-K footprint envelopes. Do not modify the board."""
from hashlib import sha256
from pathlib import Path
import sys,json
import wx
import pcbnew as pcb

J=Path(__file__).resolve().parents[1]
K=J.parents[2]/'return-carrier/revision-k'
def box(b):
    return [round(x/1e6,6) for corner in (b.GetOrigin(),b.GetEnd()) for x in corner]

def capture():
    path=K/'board/T05_Return.kicad_pcb'
    identity=sha256(path.read_bytes()).hexdigest()
    assert identity==json.loads((K/'evidence/seal.json').read_bytes())['files'][path.name]
    board=pcb.LoadBoard(str(path))
    assert box(board.GetBoardEdgesBoundingBox())==[89.975,64.975,198.025,129.025]
    items={}
    for fp in board.GetFootprints():
        ref=fp.GetReference()
        assert ref not in items
        fp.BuildCourtyardCaches()
        layer='F' if fp.GetLayer()==pcb.F_Cu else 'B'
        c=fp.GetCourtyard(pcb.F_CrtYd if layer=='F' else pcb.B_CrtYd)
        body=c.BBox() if c.OutlineCount() else fp.GetBoundingBox(False,False)
        drilled=[box(p.GetBoundingBox()) for p in fp.Pads() if p.GetDrillSize().x]
        items[ref]=dict(board_side=layer,rect=box(body),drills=drilled,
            courtyard=bool(c.OutlineCount()),footprint=fp.GetFPIDAsString())
        if ref in {'J1','J2','J3','J4','J5','J6','J7'}:
            assert layer=='F'
            pins={}
            for pad in fp.Pads():
                point=pad.GetPosition()
                drill=pad.GetDrillSize()
                assert drill.x==drill.y and drill.x>0
                pins[pad.GetNumber()]=dict(net=pad.GetNetname(),
                    center_mm=[point.x/1e6,point.y/1e6],drill_mm=drill.x/1e6)
            assert set(pins)=={'1','2'}
            items[ref]['pads']=pins
    holes=[box(c.GetBoundingBox()) for c in board.GetTracks() if isinstance(c,pcb.PCB_VIA)]
    assert len(items)==291 and sum(v['board_side']=='B'for v in items.values())==116
    assert identity==sha256(path.read_bytes()).hexdigest()
    return dict(board_sha256=identity,parts=items,via_boxes=sorted(holes))

if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--save'])
    print('read_carrier.py • check T05-K without saving a board',flush=True)
    app=wx.App(False)
    data=capture()
    dest=J/'evidence/footprints.json'
    if sys.argv[1:]==['--save']:
        dest.write_text(json.dumps(data,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n')
    assert json.loads(dest.read_bytes())==data
    print(len(data['parts']),len(data['via_boxes']))
