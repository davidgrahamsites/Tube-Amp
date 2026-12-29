"""Publish 80 T05-B trials using the actual retained 0.25 mm thermal data."""
import sys
from pathlib import Path
import material_b as geom
import loads_b as heat
from native_b import E, BOARD, CARRIER, build, sha, read
import trays_b as trays
sys.path.insert(0, str(CARRIER/"reader"))
import heat_fields as fields


def contacts(work, thin):
    grid=geom.common.solid.Grid.create("T05",geom.load(work,thin,.25),0)
    board,_,_=build(thin)
    result=fields.pad_reader(grid,geom.terminals(board,grid))
    assert len(result)==57
    return result


def main():
    work=Path(sys.argv[1])
    names=[]
    queries={}
    for metal in ("thin","nominal"):
        queries[metal]=contacts(work,metal=="thin")
        for air in ("restricted","open"):
            trays.run(work,metal,.25,air,True)
            names.append(trays.receipt(metal,.25,air).stem)
    doc,count=fields.bundle(E,work/trays.CACHE,BOARD,"T05-B",names,queries)
    assert count==80
    doc["reader"]=sha(Path(__file__))
    doc["values"]=heat.control.OPTIONS
    loads=read(heat.OUT)["results"]
    for name,row in doc["groups"].items():
        metal=name.split("-")[0]
        choices={kind:set() for kind in heat.MODES}
        for label,item in row["cases"].items():
            key=metal+"-"+label
            record=loads[key]
            kind=record["controls"]
            item["control"]=kind
            item["control_mW"]=15000*record["contact_and_pin_model"]["current_A"]
            assert label.endswith("-"+kind)
            choices[kind].add(label.rsplit("-",1)[0])
            assert len(item["parts"])==57
        assert len(choices["B"])==5 and all(v==choices["B"] for v in choices.values())
    fields.write(E/"heat-fields.js",doc,"--check" in sys.argv)


if __name__=="__main__":
    assert __debug__
    main()
