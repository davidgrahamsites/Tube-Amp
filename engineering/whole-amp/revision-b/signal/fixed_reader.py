"""Flatten the verified original fixed-trim replay for the offline current reader."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent
E=HERE.parent/"evidence"
DATA=E/"fixed-audio.json"
OUT=E/"fixed-audio-data.js"
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()


def compile_rows():
    report,original=map(read,[DATA,E/"choke-fitted.json"])
    assert not report["release"] and not report["hardware_verified"]
    assert report["source"]==sha(E/"choke-fitted.json")
    assert all(sha(HERE/n)==v for n,v in report["inputs"].items())
    a=report["aggregate"]
    records={r["case"]:r for r in original["cases"]}
    rows=[]
    for i,assembly in enumerate(report["rows"],1):
        source=records[assembly["original"]]
        r=source["request"]
        assert source["fit"]["final"]==assembly["circuit"] and r["hz"]==assembly["selected_Hz"]
        shots=[]
        for m in sorted(assembly["measurements"],key=lambda q:q["hz"]):
            v=m["values"]
            assert m["base"]==(m["hz"]==r["hz"])
            assert abs(v["trim_ohm"]-source["fit"]["trim_ohm"])<1e-8
            assert v["margin_V"]==min(v["lower_V"],v["upper_V"])
            shots.append([m["hz"],*[v[k] for k in ("voltage_Vpk","margin_V","filter_A","demand_W","coil_W","rms_leg_A")]])
        assert [z[0]for z in shots]==[20,1000,20000]
        rows.append(dict(id=i,anchor=r["hz"],pf=r["pf"],low=r["low"],high=r["high"],side=r["side"],
                         trim=v["trim_ohm"],cg=r["Cg_pF"],tag=assembly["original"],shots=shots))
    assert len(rows)==len({r["tag"]for r in rows})==54
    modes=a["budget"]["scenarios"]
    for mode in modes:
        current=[mode["pvcc_A"]+mode["analog_and_protection_A"]+shot[3]+(shot[4]+mode["unmodeled_W"])/mode["rail_V"]
                  for row in rows for shot in row["shots"]]
        assert abs(max(current)-mode["peak"]["A"])<1.e-11
        for k,limit in a["limits_A"].items():
            assert sum(x<=limit for x in current)==mode["under"][k]
    return dict(rows=rows,limits=a["limits_A"],modes=modes,source=sha(DATA))


if __name__=="__main__":
    assert __debug__
    data=compile_rows()
    txt="window.ORIGINAL_AUDIO="+json.dumps(data,separators=(",",":"),allow_nan=False)+";\n"
    if "--check" in sys.argv:assert txt==OUT.read_text()
    else:OUT.write_text(txt)
    print("fixed_reader.py",len(data["rows"]),len(data["modes"]),"scenarios, 1,944 matched inputs")
