"""Prepare only sealed E coordinates and E heat arrays for the common map reader."""
from pathlib import Path
import sys,json
import thermal_e as tc
from thermal_e import E,read,sha,m,mat,trays,loads
sys.path.insert(0,str(m.n.CARRIER/"reader"))
import heat_fields as fields
from vectors import path


def copper():
    b,_,_=m.n.build(False)
    lay=b.copper_layers
    def xy(x,y):return [round(x-90,5),round(y-65,5)]
    def net(p):return p.net.split("/")[-1] if not p.net.startswith("unconnected-") else "NC"
    pads=[[net(p),p.ref+"."+p.number,[lay.index(k) for k in p.layers],*xy(p.x,p.y),path(p.geom)]
          for p in b.pads() if p.number]
    holes=[[*xy(p.x,p.y),p.drill] for p in b.pads() if p.drill]
    tracks=[[net(q),lay.index(q.layer),*xy(*q.start),*xy(*q.end),q.width] for q in b.tracks]
    vias=[[net(q),*xy(q.x,q.y),q.diameter,q.drill] for q in b.vias]
    zones=[[net(z),lay.index(k),path(p)] for z in b.zones for k,p in z.fills.items()]
    assert tuple(map(len,(pads,tracks,vias,zones)))==(147,205,63,3) and not b.arcs
    return dict(board=sha(m.BOARD),layers=lay,edge=path(b.edge),pads=pads,tracks=tracks,vias=vias,
        zones=zones,holes=holes,parts={f.ref:[f.value,*xy(f.x,f.y)] for f in b.footprints})


def export(work,check):
    geometry=copper()
    script="window.T05_BOARD="+json.dumps(geometry,separators=(",",":"),allow_nan=False)+";\n"
    path0=E/"heat-board.js"
    if check:assert path0.read_text()==script
    else:path0.write_text(script)
    names=[]
    queries={}
    for metal in ("thin","nominal"):
        thin=metal=="thin"
        grid=mat.common.solid.Grid.create("T05",mat.load(work,thin,.25),0)
        board,_,_=m.n.build(thin)
        queries[metal]=fields.pad_reader(grid,mat.terminals(board,grid))
        assert len(queries[metal])==58
        for air in ("restricted","open"):
            trays.run(work,metal,.25,air,True)
            names.append(trays.receipt(metal,.25,air).stem)
    doc,count=fields.bundle(E,work/trays.CACHE,m.BOARD,"T05-E",names,queries)
    assert count==80 and geometry["board"]==doc["board"]
    doc.update(reader=sha(Path(__file__)),values=loads.control.OPTIONS,geometry=sha(path0))
    powers=read(loads.OUT)["results"]
    for name,row in doc["groups"].items():
        metal=name.split("-")[0]
        for label,item in row["cases"].items():
            rec=powers[metal+"-"+label]
            item["control"]=rec["controls"]
            item["control_mW"]=15000*rec["contact_and_pin_model"]["current_A"]
            assert label.endswith("-"+rec["controls"]) and len(item["parts"])==58
    fields.write(E/"heat-fields.js",doc,check)


if __name__=="__main__":
    assert __debug__
    with tc.adapted():export(m.Cache(sys.argv[1]),"--check" in sys.argv)
