"""Save the reviewed T05-F native study once. Reject untracked changes. Replot on request."""
from pathlib import Path
import json,sys,subprocess,re
from tempfile import TemporaryDirectory
import lands_f as c
import inspect_f as scan
from lands_f import D,PARENT,HERE,read
from seal_b import digest
from seal_e import validate as original

BOARD=HERE/"board"
E=HERE/"evidence"
LOG=E/"seal.json"
REVIEWS=[
    "The cover names T05-F. It identifies the new bias contact, series pair and open loss check. The study hold is visible.",
    "The divider is 5.10 kΩ. The two filter banks are marked FIT. The note calls for R3 through R6 measurements. The 47 µF reservoir stays with the divider. J7 feeds only R1 from the 15 V rail when closed. R17 separates the midpoint from U1.5.",
    "R18 links C10 to LINP. R19 links C11 to LINN. The 43.2 kΩ MUTE pull reaches pin 12. Both right inputs go to ground. SYNC stays open. ENABLE, PLAY and MODE_BD remain distinct.",
    "The left chokes feed separate shunts and the isolated winding connector. Each right output has its own bootstrap only.",
    "The two PVCC bypass groups and the AVCC pair have visible ground returns. The exposed pad and four separate mounting holes are legible."]


def native(folder):
    wanted=set(read(PARENT/"evidence/seal.json")["files"])|{"T05_Study.pretty/"+c.LAND+".kicad_mod"}
    found={str(p.relative_to(folder)) for p in list(folder.glob("*.kicad_*"))+list((folder/"T05_Study.pretty").glob("*.kicad_mod"))
           if p.suffix not in (".kicad_prl",)}
    assert found=={k for k in wanted if ".kicad_" in k} and len(wanted)==15
    assert not any(x.name.endswith(".lck") for x in folder.iterdir())
    return {k:digest(folder/k) for k in sorted(wanted)}


def sources():
    return {p.name:digest(p) for p in sorted(HERE.glob("*.py"))}


def locked():
    receipt=read(LOG)
    assert native(BOARD)==receipt["files"]
    assert sources()==receipt["sources"]
    assert receipt["evidence"]=={p:digest(E/p) for p in receipt["evidence"]}
    assert receipt["parent"]==digest(PARENT/"evidence/seal.json")
    assert not receipt["release"] and not receipt["hardware_verified"]
    assert not receipt["operation_authorized"]
    return receipt


def validate(cli=None):
    original()
    receipt=locked()
    geom=read(E/"geometry.json")
    assert receipt["files"][scan.PCB]==geom["board_sha256"]
    assert len(receipt["visual"])==5 and sum(sum(d.values()) for d in geom["apertures"].values())==48
    if cli:
        with TemporaryDirectory(prefix="t05-f-views-") as temp:
            folder=Path(temp)
            subprocess.run([cli,"pcb","export","svg","--mode-multi","--black-and-white","--exclude-drawing-sheet",
                "--drill-shape-opt","0","--layers","F.Cu,F.Mask,F.Paste","-o",temp+"/",str(BOARD/scan.PCB)],
                stdout=subprocess.DEVNULL,check=True)
            assert scan.measure(BOARD,E,folder)==geom
        locked()
    print("seal_f.py 15 files, 153 pins, 118 required links, 48 plotted lands.",
          "Replotted." if cli else "Saved records.")


def empty():
    for folder in [BOARD,E]:
        assert all(p.name in ("CONTEXT.md",".DS_Store") for p in folder.iterdir()),folder


def save(home):
    assert D.parents[2] not in home.parents and home.name=="carrier-f"
    original()
    empty()
    files=native(home)
    for key in ('drc','erc'):
        clean=lambda d:{k:v for k,v in d.items()if k!='date'}
        assert clean(read(home/(key+'.json')))==clean(read(home/('recheck-'+key+'.json')))
    assert len(read(home/'identity.json')['checks'])==29
    assert scan.measure(home,home,home/"foil")==read(home/"geometry.json")
    reports={name+".json":(home/(name+".json")).read_bytes() for name in ("identity","intent","geometry","erc","drc")}
    ordered=sorted((home/"pages").glob("T05_Return*.svg"),key=lambda p:(p.stem!="T05_Return",p.name))
    assert len(ordered)==len(REVIEWS)==5
    visual=[]
    for i,(p,review) in enumerate(zip(ordered,REVIEWS),1):
        raw=p.read_text()
        assert "<script" not in raw and raw.count("<title>")==1
        name=f"sheet-{i}.svg"
        if i>=4:
            parent=(PARENT/'evidence'/name).read_text()
            assert re.sub(r'<title>.+?</title>','',raw)==re.sub(r'<title>.+?</title>','',parent)
        reports[name]=re.sub(r"<title>.*?</title>",f"<title>T05-F sheet {i}</title>",raw,count=1).encode()
        visual.append(dict(file=name,check=review,source_sha256=digest(p)))
    empty()
    for name,stamp in files.items():
        assert digest(home/name)==stamp
        (BOARD/name).parent.mkdir(exist_ok=True,parents=True)
        with (BOARD/name).open("xb") as f:f.write((home/name).read_bytes())
    assert native(BOARD)==files
    for name,raw in reports.items():
        with (E/name).open("xb") as f:f.write(raw)
    with LOG.open("x") as f:
        json.dump(dict(files=files,sources=sources(),evidence={k:digest(E/k) for k in reports},visual=visual,
            parent=digest(PARENT/"evidence/seal.json"),operation_authorized=False,release=False,hardware_verified=False),f,ensure_ascii=False,indent=1)
        f.write("\n")
    validate()


if __name__=="__main__":
    assert __debug__
    if sys.argv[1:]==["--check"]:validate()
    elif len(sys.argv)==3 and sys.argv[1]=="--replot":validate(sys.argv[2])
    elif len(sys.argv)==3 and sys.argv[1]=="--issue":save(Path(sys.argv[2]).resolve())
    else:raise SystemExit("Use --check, --replot with a KiCad CLI path or --issue with an unused review folder.")
