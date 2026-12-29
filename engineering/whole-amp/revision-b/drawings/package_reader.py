"""Read package geometry without opening a board. Use the KiCad Python interpreter."""
from pathlib import Path
import json
import sys

import wx
import pcbnew

if __name__=='__main__':
    app=wx.App(False)
    raw=json.loads(Path(sys.argv[1]).read_text())
    report={}
    for key,loc in raw.items():
        root=Path(loc)
        fp=pcbnew.FootprintLoad(str(root.parent),root.stem)
        assert fp is not None,key
        pins=[]
        for p in fp.Pads():
            pins.append(dict(number=p.GetNumber(),at_mm=[p.GetPosition().x/1e6,p.GetPosition().y/1e6],
                             bounds_mm=[p.GetSize().x/1e6,p.GetSize().y/1e6],
                             hole_mm=[p.GetDrillSize().x/1e6,p.GetDrillSize().y/1e6]))
        report[key]=pins
    print('Read',len(report),'component packages')
    Path(sys.argv[2]).write_text(json.dumps(report,indent=1,ensure_ascii=False)+'\n')
