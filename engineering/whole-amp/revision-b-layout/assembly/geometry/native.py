"""Read four unchanged KiCad boards. Use mm and a right-handed local package frame."""
from pathlib import Path
import sys,math,json,hashlib,os
import wx
import pcbnew as k

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
KLIB=Path(os.environ.get('KICAD10_3DMODEL_DIR','/Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels'))
SOURCES={a:next((BASE/'teardrop-review'/a).glob('*.kicad_pcb')) for a in ['main','power','reverb']}
SOURCES['return']=BASE.parent/'return-carrier/revision-k/board/T05_Return.kicad_pcb'
def mm(x):return round(x/1e6,6)
def xy(p):return [mm(p.x),mm(p.y)]
def triple(p):return [p.x,p.y,p.z]
def rect(r):return xy(r.GetOrigin())+xy(r.GetEnd())
def extract(name,path):
    before=path.read_bytes()
    board=k.LoadBoard(str(path))
    parts={}
    for fp in board.GetFootprints():
        key=fp.GetReference()
        assert key not in parts
        fp.BuildCourtyardCaches()
        back=fp.GetLayer()==k.B_Cu
        area=fp.GetCourtyard(k.B_CrtYd if back else k.F_CrtYd)
        box=rect(area.BBox() if area.OutlineCount() else fp.GetBoundingBox(False,False))
        ang=fp.GetOrientationDegrees()
        a=math.radians(ang)
        x,y=xy(fp.GetPosition())
        pads=[]
        for p in fp.Pads():
            px,py=xy(p.GetPosition())
            dx,dy=px-x,y-py
            loc=[round(dx*math.cos(a)+dy*math.sin(a),5),round((-dx*math.sin(a)+dy*math.cos(a))*(-1 if back else 1),5)]
            pads.append(dict(pin=p.GetNumber(),net=p.GetNetname(),xy=[px,py],local=loc,size=xy(p.GetSize()),drill=xy(p.GetDrillSize()),angle=p.GetOrientationDegrees(),shape=int(p.GetShape()),metal=p.GetAttribute()!=k.PAD_ATTRIB_NPTH))
        models=[]
        for z in fp.Models():
            file=z.m_Filename
            ref=Path(file.replace('${KICAD10_3DMODEL_DIR}',str(KLIB)))
            models.append(dict(file=file,available=ref.is_file(),offset=triple(z.m_Offset),rotation=triple(z.m_Rotation),scale=triple(z.m_Scale)))
        item=fp.Reference()
        parts[key]=dict(value=fp.GetValue(),fp=fp.GetFPIDAsString(),xy=[x,y],angle=ang,back=back,
             yard=box,dnp=fp.IsDNP(),pads=pads,models=models,
             legend=[item.IsVisible(),item.GetLayerName(),*xy(item.GetPosition()),item.GetDrawRotation().AsDegrees(),mm(item.GetTextHeight()),mm(item.GetTextThickness())])
    border=[]
    for item in board.GetDrawings():
        if item.GetLayer()!=k.Edge_Cuts:continue
        border.append([int(item.GetShape()),xy(item.GetStart()),xy(item.GetEnd())])
    hole=[]
    for line in board.GetTracks():
        if isinstance(line,k.PCB_VIA):hole.append([*xy(line.GetPosition()),mm(line.GetDrillValue())])
    assert before==path.read_bytes()
    return dict(file=str(path.relative_to(BASE.parent)),sha256=hashlib.sha256(before).hexdigest(),
        outline=border,limits=rect(board.GetBoardEdgesBoundingBox()),layers=board.GetCopperLayerCount(),
        thickness=mm(board.GetDesignSettings().GetBoardThickness()),parts=parts,vias=hole)
if __name__=='__main__':
    assert __debug__
    app=wx.App(False)
    data={}
    for name,p in SOURCES.items():
        d=data[name]=extract(name,p)
        print(name,len(d['parts']),sum(s['back'] for s in d['parts'].values()),d['layers'],d['limits'],len(d['outline']),list(set(e[0]for e in d['outline'])),[k for k,r in d['parts'].items()if r['dnp']][:12])
    assert [len(x['parts'])for x in data.values()]==[140,215,94,291]
    result=json.dumps(dict(boards=data,version=k.Version()),sort_keys=True,separators=(',',':'))+'\n'
    out=HERE.parent/'evidence/native.json'
    if sys.argv[1:]==['--save']:out.write_text(result)
    assert result==out.read_text()
