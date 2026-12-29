"""Read only. Export native footprint and visible legend boxes to the calling check."""
import hashlib
import json
from pathlib import Path
import sys
import wx
import pcbnew as k


def box(b):
    return [*k.ToMM(b.GetOrigin()),*k.ToMM(b.GetEnd())]


def read(path):
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    board=k.LoadBoard(str(path))
    refs={}
    marks=[]
    def legend(obj, tag, ref):
        if obj.GetLayer() in (k.F_SilkS,k.B_SilkS):
            marks.append([board.GetLayerName(obj.GetLayer()),tag,ref,box(obj.GetBoundingBox())])
    for fp in board.GetFootprints():
        ref=fp.GetReference()
        assert fp.GetLayer()==k.F_Cu and fp.Reference().IsVisible()
        fp.BuildCourtyardCaches()
        court=fp.GetCourtyard(k.F_CrtYd)
        area=court.BBox() if court.OutlineCount() else fp.GetBoundingBox(False,False)
        refs[ref]=dict(xya=[*k.ToMM(fp.GetPosition()),fp.GetOrientationDegrees()],
                       court=box(area),label=box(fp.Reference().GetBoundingBox()),
                       text_angle=fp.Reference().GetTextAngleDegrees(),model=bool(fp.Models().size()),
                       part=fp.GetFPIDAsString())
        legend(fp.Reference(),'reference',ref)
        for item in fp.GraphicalItems():
            legend(item,'mark',ref)
    for item in board.GetDrawings():
        legend(item,'board',item.GetText() if isinstance(item,k.PCB_TEXT) else 'graphic')
    assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
    return dict(hash=digest,kicad=k.GetBuildVersion(),refs=refs,marks=marks)


if __name__=='__main__':
    print('face_read.py • read Main footprints and markings only',file=sys.stderr,flush=True)
    app = wx.App(False)
    print(json.dumps(read(Path(sys.argv[1]).resolve())))
