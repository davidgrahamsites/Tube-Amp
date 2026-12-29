"""Extract absolute tool centers and track sizes with KiCad's own board reader."""
from native_jobs import BOARDS,BASE,receipt,json,sys,Path
import pcbnew as k
from collections import Counter
def mm(n):return round(n/1e6,6)
def xy(p):return [mm(p.x),mm(p.y)]
def gather(b,stem):
    path=BASE/b/(stem+'.kicad_pcb')
    board=k.LoadBoard(str(path))
    holes=[]
    parts={}
    tracks=Counter()
    for item in board.GetFootprints():
        r=item.GetReference()
        assert r not in parts
        pins={}
        for p in item.Pads():
            x,y=xy(p.GetPosition())
            w,h=xy(p.GetDrillSize())
            if w>0:
                assert w==h or p.GetOrientationDegrees()%90==0
                if p.GetOrientationDegrees()%180: w,h=h,w
                holes.append([r+'.'+p.GetNumber(),p.GetAttribute()!=k.PAD_ATTRIB_NPTH,x,y,w,h])
            if p.GetNumber():
                assert p.GetNumber() not in pins or pins[p.GetNumber()]==p.GetNetname()
                pins[p.GetNumber()]=p.GetNetname()
        parts[r]=dict(footprint=item.GetFPIDAsString(),value=item.GetValue(),pins=pins)
    for tr in board.GetTracks():
        if isinstance(tr,k.PCB_VIA):
            d=mm(tr.GetDrillValue())
            assert tr.GetViaType()==k.VIATYPE_THROUGH
            holes.append(['via',True,*xy(tr.GetPosition()),d,d])
        else:tracks[(tr.GetNetname(),board.GetLayerName(tr.GetLayer()),mm(tr.GetWidth()))]+=1
    return dict(parts=parts,holes=sorted(holes),tracks=[[*r,n] for r,n in sorted(tracks.items())],layers=board.GetCopperLayerCount())
if __name__=='__main__':
    assert __debug__
    receipt()
    out={b:gather(b,stem) for b,stem in BOARDS.items()}
    for b,rec in out.items():print(b,len(rec['holes']),sum(h[-2]!=h[-1]for h in rec['holes']),len(rec['parts']),sum(t[-1]for t in rec['tracks']))
    Path(sys.argv[1]).write_text(json.dumps(out,sort_keys=True))
