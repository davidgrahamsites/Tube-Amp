"""Exercise rule precedence on known bad and known clear copper pairs. No production board edits."""
from tempfile import TemporaryDirectory
from pathlib import Path
import json
import shutil
import assemble
from assemble import mm,k
from paths import E,cli,read,sha,pcb,dump

# Space each test row far from its neighbors. Values are actual edge gaps.
SCENES=[
 ('front through air','B_RAW','GND',5.20,0,'clearance'),
 ('front surface','B_SCREEN','GND',6.90,0,'creepage'),
 ('rear surface pair','B_RAW','B_SCREEN',8.50,7,'creepage'),
 ('front surface clear','B_RECT','B_SCREEN',10.50,0,None),
 ('inner air','B_RAW','GND',5.15,2,'clearance'),
 ('inner clear','B_RAW','B_RECT',6.50,2,None),
 ('bias surface','BIAS_OUT','GND',3.2,0,'creepage'),
 ('bias gap','BIAS_OUT','GND',2.3,3,'clearance'),
 ('bias clear','BIAS_OUT','GND',4.3,7,None),
 ('process gap','+5V','GND',.2,0,'clearance'),
 ('process clear','+5V','GND',.35,0,None)]


def create(dst):
    b=k.BOARD()
    b.SetCopperLayerCount(8)
    shape=dict(outline=[[0,0],[115,0],[115,340],[0,340]])
    assemble.edges(b,'coupon',shape)
    assemble.perimeters(b,'coupon',shape)
    nets={}
    def lane(label,layer,y,x=30,w=.60):
        if label not in nets:
            nets[label]=k.NETINFO_ITEM(b,label)
            b.Add(nets[label])
        t=k.PCB_TRACK(b)
        t.SetNet(nets[label])
        t.SetLayer(layer)
        t.SetStart(mm((x,y)))
        t.SetEnd(mm((x+14,y)))
        t.SetWidth(k.FromMM(w))
        b.Add(t)
    for j,(id,a,c,d,layer,_) in enumerate(SCENES):
        lay=k.F_Cu if not layer else k.B_Cu if layer==7 else getattr(k,'In'+str(layer)+'_Cu')
        lane(a,lay,j*28+15)
        lane(c,lay,j*28+15+d+.60)
    lane('B_RAW',k.F_Cu,315,x=5.2)
    lane('B_RAW',k.F_Cu,315,x=55)
    lane('+5V',k.F_Cu,312,x=89,w=.27)
    lane('+15V',k.F_Cu,327,x=89,w=.70)
    k.SaveBoard(str(dst),b)


def test():
    with TemporaryDirectory() as tmp:
        f=Path(tmp)/'PowerControl_B.kicad_pcb'
        create(f)
        for ext in ('.kicad_pro','.kicad_dru'):
            shutil.copyfile(pcb('power',ext),f.with_suffix(ext))
        out=f.with_suffix('.json')
        cli('pcb','drc','--format','json','--all-track-errors','-o',out,f)
        violations=read(out)['violations']
    # Isolated tracks deliberately have no loads. Retain every other DRC finding.
    active=[v for v in violations if v['type']!='track_dangling']
    got=[[] for _ in SCENES]
    other=[]
    for v in active:
        y=v['items'][0]['pos']['y']
        if y>302:other.append(v)
        else:got[round((y-15)/28)].append(v)
    cases=[]
    for scene,items in zip(SCENES,got):
        a,b,c,g,l,expected=scene
        kinds=[v['type'] for v in items]
        print(a,expected,kinds)
        cases.append(dict(name=a,nets=[b,c],gap_mm=g,layer=l,expected=expected,
            observed=kinds,pass_case=not kinds if expected is None else expected in kinds,
            findings=[v['description'] for v in items]))
    print([(v['type'],v['description']) for v in other])
    assert all(r['pass_case'] for r in cases)
    assert sum(v['type']=='track_width' for v in other)==2
    assert sum(v['type']=='copper_edge_clearance' for v in other)==1
    dump(E/'rule-challenge.json',dict(cases=cases,additional=other,isolated_tracks=len(violations)-len(active),
        project=sha(pcb('power','.kicad_pro')),rules=sha(pcb('power','.kicad_dru')),release=False))


if __name__=='__main__':
    test()
