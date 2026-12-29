"""Issue only the reviewed T05-B development project. Preserve T05-A, B1 and any editor changes."""
from pathlib import Path
import re,sys,json
from population import D,read,contract,check,HERE
from xml.etree import ElementTree as ET
from shapely import Point,union_all
sys.path[:0]=[str(D/'proof'),str(D/'placement-b')]
import issue as previous
from issue import digest,native
import native_audit as audit
import check_placement as placement
from electrical import a

E=HERE/'evidence'
OUT=HERE/'board'
LOG=E/'seal.json'
FILES=['intent.json','erc.json','drc.json','identity.json','geometry.json']
REVIEW=[
    'The cover names T05-B. Four sheet blocks and the hold notes clear the title block.',
    'The 5.10 kΩ divider, the two capacitor banks, the midpoint and both test pads are distinct. The text gives both installed totals.',
    'The MUTE pin has 43.2 kΩ to ground. The MODE_BD pin has 33 kΩ. The revised R16 symbol and the ground label are clear. Both contacts remain independent.',
    'The positive and negative chokes have separate shunt branches. C13 and C14 return to the switching side. The right outputs remain separate.',
    'The two supply bypass groups, center pad and ground pins have separate readable labels. All four mounting holes are unconnected.']


def guard():
    previous.check()
    if LOG.is_file():assert native(OUT)==read(LOG)['files']
    else:assert all(q.name in ('.DS_Store','CONTEXT.md') for q in OUT.iterdir())
    assert not any(q.name.endswith('.lck')for q in OUT.iterdir())


def verify(home,proof):
    d=read(proof/'drc.json')
    assert set(d['included_severities'])=={'error','warning','exclusion'}
    assert all(d[k]==[]for k in ['violations','unconnected_items','ignored_checks','schematic_parity'])
    assert d['source']=='T05_Return.kicad_pcb'and d['kicad_version']=='10.0.6'
    x=read(proof/'erc.json')
    assert len(x['sheets'])==5 and all(not z['violations']for z in x['sheets'])
    expected=check(contract())
    ident=read(proof/'identity.json')
    assert ident['components']==expected==read(proof/'intent.json')
    assert ident['revision']=='T05-B'and len(ident['checks'])==9
    assert all(digest(home/p)==v for p,v in ident['schematic_hashes'].items())
    rules=read(home/'T05_Return.kicad_pro')
    assert not rules['erc']['erc_exclusions'] and 'ignore' not in rules['erc']['rule_severities'].values()
    report=read(proof/'geometry.json')
    assert report['trial_sha256']==digest(home/d['source']) and report['drc_hash']==digest(proof/'drc.json')
    board=audit.adapter.load_board(home/d['source'])
    assert not board.warnings and not board.stackup.defaults_used
    assert [q.thickness_mm for q in board.stackup.copper]==[.070,.018,.018,.070]
    assert (len(board.footprints),len(board.tracks),len(board.vias),len(board.zones))==(61,204,63,3)
    values={q.ref:q.value for q in board.footprints}
    assert values=={k:r['value']for k,r in expected.items()}
    pins={(q.ref,q.number):q.net.split('/')[-1]for q in board.pads()if q.number}
    assert len(pins)==145 and len(set(pins.values()))==31
    for key,r in expected.items():
        for n,net in r['pins'].items():
            if net:assert pins[key,n]==net
            else:assert (key,n)==('U2','16')and pins[key,n].startswith('unconnected-')
    assert audit.exposed(board)==read(D/'evidence/native.json')['pad33']
    metal=union_all([p.geom for p in board.pads()if p.number]+[q.geom for q in board.tracks+board.vias]+
          [q for z in board.zones for q in z.fills.values()])
    clear=[round(Point(p.x,p.y).distance(metal),5)for p in board.pads()if p.kind=='np_thru_hole']
    assert len(clear)==4 and min(clear)>=4.35
    return dict(board_sha256=digest(home/d['source']),drawing=digest(home/'T05_Return.kicad_sch'),
        kicad=d['kicad_version'],loopviz=audit.adapter.version(),layers_mm=[.070,.018,.018,.070],
        erc=0,drc=0,ignored_checks=[],parity=0,open_connections=0,pins=len(pins),
        required_links=len(pins)-len(set(pins.values())),references=61,tracks=204,vias=63,thermal_vias=32,
        mounting_radius_mm=clear,release=False,hardware_verified=False)


def sources():
    return {str(p.relative_to(D)):digest(p)for folder in [HERE,D/'placement-b']for p in sorted(folder.glob('*.py'))}


def validate():
    guard()
    receipt=read(LOG)
    assert receipt['evidence']=={k:digest(E/k)for k in receipt['evidence']}
    assert sources()==receipt['source']
    assert receipt['proof']==verify(OUT,E) and not receipt['release'] and not receipt['hardware_verified']
    print('seal_b.py',len(receipt['files']),'files, 61 parts, 145 pins, 114 required links. T05-A unchanged.')


def publish(home):
    assert D.parents[2] not in home.parents and home.name=='carrier-b'
    guard()
    issued=native(home)
    assert placement.check(home)==read(home/'geometry.json')
    summary=verify(home,home)
    ordered=sorted((home/'pages').glob('T05_Return*.svg'),key=lambda p:(p.stem!='T05_Return',p.name))
    assert len(ordered)==5
    reports={p:(home/p).read_bytes()for p in FILES}
    reviews=[]
    for k,p in enumerate(ordered,1):
        txt=p.read_text()
        assert '<script'not in txt
        name=f'sheet-{k}.svg'
        reports[name]=re.sub(r'<title>.*?</title>',f'<title>T05-B sheet {k}</title>',txt,count=1).encode()
        reviews.append(dict(sheet=k,file=name,source_hash=digest(p),visual=REVIEW[k-1]))
    guard()
    for name,stamp in issued.items():
        p=OUT/name
        p.parent.mkdir(exist_ok=True,parents=True)
        assert digest(home/name)==stamp
        if not p.exists() or digest(p)!=stamp:p.write_bytes((home/name).read_bytes())
    assert native(OUT)==issued
    for name,content in reports.items():(E/name).write_bytes(content)
    LOG.write_text(json.dumps(dict(files=issued,proof=summary,source=sources(),visual=reviews,
        evidence={k:digest(E/k)for k in reports},release=False,hardware_verified=False),indent=1,ensure_ascii=False)+'\n')
    validate()


if __name__=='__main__':
    if sys.argv[1:]==['--check']:validate()
    elif len(sys.argv)==3 and sys.argv[1]=='--issue':publish(Path(sys.argv[2]).resolve())
    elif len(sys.argv)==2:
        folder=Path(sys.argv[1]).resolve()
        print(verify(folder,folder))
    else:raise SystemExit('Pass a staging folder, --issue and a staging folder or --check.')
