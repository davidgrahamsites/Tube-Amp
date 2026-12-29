"""Read only the issued T05-B hardware. Extract geometry and exact terminal assignments."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
import json,math,re,shutil,subprocess,sys

from loopviz.io.base import load_board

HERE=Path(__file__).resolve().parent
NATIVE=HERE.parent/'board'
E=HERE.parent/'evidence'
PCB=NATIVE/'T05_Return.kicad_pcb'
DEST=HERE/'evidence/copper.js'
EXPECTED=dict(references=61,pins=145,required_links=114,tracks=204,vias=63,thermal_vias=32)


def read(p):return json.loads(p.read_bytes())
def digest(p):return sha256(p.read_bytes()).hexdigest()


def verify_issue():
    s=read(E/'seal.json')
    for folder,key,n in [(NATIVE,'files',13),(E,'evidence',10)]:
        assert len(s[key])==n and all(digest(folder/p)==h for p,h in s[key].items())
    proof=s['proof']
    assert proof['board_sha256']==digest(PCB) and proof['kicad']=='10.0.6'
    assert not s['release'] and not s['hardware_verified'] and len(s['visual'])==5
    assert all(proof[k]==v for k,v in EXPECTED.items())
    assert all(proof[k]==0 for k in ('erc','drc','parity','open_connections'))
    assert not proof['ignored_checks']
    drc=read(E/'drc.json')
    assert all(not drc[k]for k in ('violations','unconnected_items','schematic_parity','ignored_checks'))
    assert set(drc['included_severities'])=={'warning','exclusion','error'}
    nets=read(E/'identity.json')
    assert nets['components']==read(E/'intent.json') and nets['revision']=='T05-B'
    assert nets['no_connect']==['U2.16'] and nets['pin_count']==145
    assert not any(s['violations']for s in read(E/'erc.json')['sheets'])
    return digest(E/'seal.json'),nets['components']


def silk(kicad,folder,face,parts):
    """Use the native page origin to keep both plots aligned to copper."""
    file=folder/(face+'.svg')
    subprocess.run([kicad,'pcb','export','svg','--mode-single','--page-size-mode','0',
        '--exclude-drawing-sheet','--layers',face+'.Silkscreen','-o',file,folder/PCB.name],
        check=True,stdout=subprocess.DEVNULL)
    root=ET.parse(file).getroot()
    labels=[s.text for s in root.iter()if s.tag.endswith('}text')]
    assert any(t.startswith('T05-B')for t in labels)
    if face=='F':assert all(labels.count(r)==1 for r in parts)
    groups=defaultdict(list)
    for g in root:
        style=g.get('style','')
        m=re.search(r'stroke-width:([.\d]+)',style)
        if not m:continue
        assert not g.get('transform')
        w=float(m[1])
        for s in g.iter():
            kind=s.tag.split('}')[-1]
            if kind=='path':
                assert not s.get('transform')
                groups[w].append(' '.join(s.get('d').split()))
            elif kind=='circle':
                x,y,r=[float(s.get(k))for k in ('cx','cy','r')]
                groups[w].append(f'M{x-r:g} {y:g}a{r:g} {r:g} 0 1 1 {2*r:g} 0a{r:g} {r:g} 0 1 1 {-2*r:g} 0')
            elif kind in ('line','rect','ellipse','polygon','polyline'):raise ValueError('Unmapped ink type '+kind)
    assert len(groups)>=3
    return [[w,''.join(v)]for w,v in sorted(groups.items())]


def path(p):
    def ring(r):
        return 'M'+' '.join(f'{x:.5f},{y:.5f}'for x,y in list(r.coords)[:-1])+'Z'
    if p.geom_type=='MultiPolygon':return ''.join(path(q)for q in p.geoms)
    return ring(p.exterior)+''.join(ring(h)for h in p.interiors)


def xy(point):return [round(x,6)for x in point]
def net(q):return 'NC'if q.net.startswith('unconnected-')else q.net.split('/')[-1]


def extract(kicad):
    token,expected=verify_issue()
    b=load_board(PCB)
    assert not b.arcs and b.edge.bounds==(90.,65.,198.,129.)
    assert b.copper_layers==['F.Cu','In1.Cu','In2.Cu','B.Cu'] and not b.stackup.defaults_used
    foil=[round(x.thickness_mm*1e3)for x in b.stackup.copper]
    assert foil==[70,18,18,70]
    parts={}
    for f in b.footprints:
        info=expected[f.ref]
        assert info['value']==f.value
        part=info['fields']
        parts[f.ref]=dict(value=f.value,center=xy((f.x,f.y)),pads=info['pins'],footprint=info['footprint'].split(':')[-1],
          code=part['China code'],part=part['Trial part'],note=part['Carrier note'],padOnly=info['pad_only'])
    assert len(parts)==len(expected)==len(b.footprints)==61
    pads={}
    holes=[]
    nets=defaultdict(list)
    for p in b.pads():
        if p.number:
            pin=p.ref+'.'+p.number
            assert pin not in pads and net(p)==(parts[p.ref]['pads'][p.number]or 'NC')
            pads[pin]=[net(p),[b.copper_layers.index(k)for k in p.layers],*xy((p.x,p.y)),path(p.geom)]
            nets[net(p)].append(pin)
        if p.drill:holes.append([p.ref,*xy((p.x,p.y)),p.drill,p.kind=='np_thru_hole'])
    assert len(pads)==145 and sum(len(v)-1 for v in nets.values())==114
    assert len(nets)==31 and nets['NC']==['U2.16']
    assert all(len(v)>1 for k,v in nets.items()if k!='NC')
    assert all(q.layer=='F.Cu' for q in b.tracks)
    tracks=[[net(q),*xy(q.start),*xy(q.end),q.width]for q in b.tracks]
    vias=[[net(q),*xy((q.x,q.y)),q.diameter,q.drill]for q in b.vias]
    zones=[[net(z),b.copper_layers.index(k),path(p)]for z in b.zones for k,p in z.fills.items()]
    assert len(zones)==3 and len(tracks)==204 and len(vias)==63
    assert sum(q.drill==.2 and q.net=='GND' for q in b.vias)==32
    assert sum(q[-1]for q in holes)==4 and not any(net(t)=='NC' for t in b.tracks+b.vias)
    lengths={n:round(math.fsum(math.dist(t.start,t.end)for t in b.tracks if net(t)==n),4)for n in nets}
    with TemporaryDirectory()as scratch:
        folder=Path(scratch)
        shutil.copyfile(PCB,folder/PCB.name)
        ink=[silk(kicad,folder,side,parts)for side in 'FB']
    data=dict(revision='T05-B',seal=token,board=digest(PCB),layers=b.copper_layers,foil=foil,
      edge=path(b.edge),parts=parts,pads=pads,nets=nets,tracks=tracks,lengths=lengths,vias=vias,
      holes=holes,zones=zones,ink=ink)
    assert verify_issue()[0]==token
    return 'window.T05B='+json.dumps(data,separators=(',',':'),ensure_ascii=False,allow_nan=False)+';\n'


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<2:raise SystemExit('Use vectors.py KICAD_CLI [--check] with assertions on.')
    exe=Path(sys.argv[1])
    assert subprocess.check_output([exe,'version'],text=True).strip()=='10.0.6'
    doc=extract(exe)
    if sys.argv[2:]==['--check']:assert DEST.read_text()==doc
    elif sys.argv[2:]:raise ValueError('Unexpected options')
    else:DEST.write_text(doc,encoding='utf-8')
    print('T05-B · 13 native files and 10 records verified ·',len(doc),'characters ·',digest(DEST)[:16])
