"""Use KiCad's effective mask and copper polygons. Never save a PCB file."""
from pathlib import Path
import json
import sys
import pcbnew as k

CACHE = Path.home()/"Library/Caches/RenegadeEngineering/current"
WINDOW = (167.,46.,230.,77.)


def xy(v):
    return [k.ToMM(v.x),k.ToMM(v.y)]


def ring(chain):
    return [xy(chain.CPoint(j)) for j in range(chain.PointCount())]


def local_shapes(board,layer):
    result = k.SHAPE_POLY_SET()
    board.ConvertBrdLayerToPolygonalContours(layer,result)
    nearby = []
    x0,y0,x1,y1 = WINDOW
    for i in range(result.OutlineCount()):
        pts = ring(result.COutline(i))
        xs,ys = zip(*pts)
        if min(xs)>x1 or max(xs)<x0 or min(ys)>y1 or max(ys)<y0:
            continue
        holes = [ring(result.CHole(i,j)) for j in range(result.HoleCount(i))]
        nearby.append(dict(outer=pts,holes=holes))
    return dict(count=result.OutlineCount(),nearby=nearby)


def terminals(board):
    sides = [k.F_Cu,k.B_Cu]
    pads = {}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref not in ("C29","C30"):
            continue
        assert fp.GetLayer()==k.F_Cu and fp.GetValue()=="56u 600V"
        for p in fp.Pads():
            number = p.GetNumber()
            key = ref+"."+(number or "slot")
            assert key not in pads
            assert all(p.IsOnLayer(side) for side in (k.F_Mask,k.B_Mask))
            margins = [k.ToMM(p.GetSolderMaskExpansion(side)) for side in (k.F_Mask,k.B_Mask)]
            assert margins==[0.,0.]
            if number:
                assert p.GetAttribute()==k.PAD_ATTRIB_PTH and all(p.FlashLayer(side) for side in sides)
                assert p.GetShape()=={"1":k.PAD_SHAPE_ROUNDRECT,"2":k.PAD_SHAPE_CIRCLE}[number]
                assert xy(p.GetSize())==[4.,4.] and xy(p.GetDrillSize())==[2.,2.]
                assert p.GetNetname()=={"1":"B_RAW","2":"GND"}[number]
            else:
                assert p.GetAttribute()==k.PAD_ATTRIB_NPTH and p.GetShape()==k.PAD_SHAPE_OVAL
                assert xy(p.GetSize())==xy(p.GetDrillSize())==[1.3,11.]
                assert abs(p.GetOrientationDegrees())%180==90
            corner = k.ToMM(p.GetRoundRectCornerRadius(k.F_Cu)) if number=="1" else 0.
            assert not number=="1" or corner==.25
            pads[key] = dict(xy_mm=xy(p.GetPosition()),native_size_mm=xy(p.GetSize()),
                native_drill_mm=xy(p.GetDrillSize()),rotation_deg=p.GetOrientationDegrees(),
                plated=bool(number),net=p.GetNetname(),corner_radius_mm=corner,
                mask_expansion_mm=margins)
    assert len(pads)==6
    return pads


def inspect(path):
    assert path.resolve().parent.parent==CACHE.resolve() and path.parent.name.startswith("RenegadeSeal-")
    board = k.LoadBoard(str(path))
    settings = board.GetDesignSettings()
    assert board.GetCopperLayerCount()==8 and settings.m_SolderMaskExpansion==0
    result = {board.GetLayerName(layer):local_shapes(board,layer)
              for layer in (k.F_Mask,k.B_Mask,k.F_Cu,k.B_Cu)}
    return dict(version=k.GetBuildVersion(),parts=terminals(board),geometry=result,window_mm=list(WINDOW),
        mask_margin_mm=k.ToMM(settings.m_SolderMaskExpansion),
        board_via_tent=[bool(settings.m_TentViasFront),bool(settings.m_TentViasBack)])


if __name__=="__main__":
    print("seal_kicad.py  /  read both mask faces and both outer foils",flush=True)
    path = Path(sys.argv[1])
    report = inspect(path)
    (path.parent/"polygons.json").write_text(json.dumps(report,allow_nan=False))

