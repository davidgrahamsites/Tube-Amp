"""Read the fitted B1 boards without writing a board or changing the KiCad process."""
import json
import sys
from hashlib import sha256
from pathlib import Path
import wx
import pcbnew as pcb

ROOT = Path(__file__).resolve().parents[2] / 'revision-b-layout'
BR = ROOT / 'build-review'
sys.path.insert(0,str(BR))
from native_jobs import BASE, BOARDS, receipt


def outline_box(b):
    return [round(x / 1e6,6) for corner in (b.GetOrigin(), b.GetEnd()) for x in corner]


def read(key, stem, profile):
    path = (BASE / key / (stem+'.kicad_pcb') if key!='T05' else
            ROOT.parent/'return-carrier/revision-k/board/T05_Return.kicad_pcb')
    digest = sha256(path.read_bytes()).hexdigest()
    assert digest == profile['hash']
    board = pcb.LoadBoard(str(path))
    rows,limits = {},{}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        assert ref not in rows
        fp.BuildCourtyardCaches()
        front=fp.GetLayer()==pcb.F_Cu
        c=fp.GetCourtyard(pcb.F_CrtYd if front else pcb.B_CrtYd)
        extent=c.BBox() if c.OutlineCount() else fp.GetBoundingBox(False,False)
        assert ref not in limits
        limits[ref]=(outline_box(extent),'front' if front else 'back')
        if key=='T05' and not ref.startswith(('H','J')):
            continue
        assert front
        row = dict(part=fp.GetFPIDAsString(), yard=outline_box(extent),
                   origin=[*pcb.ToMM(fp.GetPosition()), fp.GetOrientationDegrees()])
        if ref.startswith(('J','H','M')):
            row['pads'] = [list(pcb.ToMM(pad.GetPosition())) for pad in fp.Pads() if pad.GetDrillSize().x]
        rows[ref] = row
    assert len(rows) == dict(main=140, power=215, reverb=94, T05=11)[key]
    assert digest == sha256(path.read_bytes()).hexdigest()
    from math import hypot
    tools={}
    for ref,v in sorted(rows.items()):
        if not v['part'].startswith('MountingHole:'):
            continue
        x,y=v['origin'][:2]
        dist,name,side=min((hypot(max(a-x,x-c,0),max(b-y,y-d,0)),r,layer)
            for r,((a,b,c,d),layer) in limits.items() if r!=ref)
        tools[ref]=dict(distance=round(dist,5),part=name,side=side)
    out=dict(board=digest,parts=rows,tools=tools,read_count=len(limits))
    if key=='T05':
        assert len(board.GetFootprints())==291
        out['limits']=outline_box(board.GetBoardEdgesBoundingBox())
    return out


if __name__=='__main__':
    assert __debug__
    print('read_pcb.py • read fitted board courtyards and hole centers',flush=True)
    app = wx.App(False)
    receipt()
    profiles = json.loads((BR / 'evidence/profiles.json').read_bytes())
    data = {b:read(b,stem,profiles[b]) for b,stem in BOARDS.items()}
    carrier = json.loads((ROOT.parent/'return-carrier/revision-k/evidence/geometry.json').read_bytes())
    data['T05']=read('T05','',dict(hash=carrier['board_sha256']))
    p = Path(__file__).parent / 'evidence/parts.json'
    text = json.dumps(data, sort_keys=True, allow_nan=False, separators=(',',':'))+'\n'
    if sys.argv[1:] == ['--save']:
        p.write_text(text)
    assert p.read_text() == text
    print('Native parts', {k:len(t['parts']) for k,t in data.items()})
