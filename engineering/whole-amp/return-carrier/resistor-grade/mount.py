"""Compare actual T05-C copper with maker drawings. No CAD writer is used."""
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
import json
import sys

D=Path(__file__).resolve().parent
C=D.parent/'revision-c'
R=D.parents[1]/'revision-b'
sys.path.insert(1,str(R/'control-ratings'))
import lands as l

SINGLE={'R5':{'origin':[115.9,91.,0],'nets':{'1':'DIV','2':'SUM_LP'}}}
DUAL={'R5a':{'origin':[114.8,90.,90],'nets':{'1':'DIV','2':'R5_MID'}},
      'R5b':{'origin':[117.,90.,-90],'nets':{'1':'R5_MID','2':'SUM_LP'}}}
PTFR=(3.,1.2,1.)
TOL=.2
REFS=('R3','R4','R5','R6')


def read(path):return json.loads(path.read_bytes())
def sha(path):return sha256(path.read_bytes()).hexdigest()


def contract():
    seal=read(C/'evidence/seal.json')
    assert not any(seal[k]for k in ('release','hardware_verified'))
    for file,digest in seal['files'].items():assert sha(C/'board'/file)==digest
    for name in ('intent.json','geometry.json'):assert sha(C/'evidence'/name)==seal['evidence'][name]
    intent=read(C/'evidence/intent.json')
    board=l.sexpdata.loads((C/'board/T05_Return.kicad_pcb').read_text())
    rules=read(C/'board/T05_Return.kicad_pro')
    assert all(q['clearance']==.2 for q in rules['net_settings']['classes'])
    floor=rules['board']['design_settings']['rules']
    assert [floor[k]for k in ('min_clearance','min_hole_clearance','min_silk_clearance')]==[.2,.245,.1]
    return board,{k:intent[k]for k in REFS},len(seal['files'])


def installed(pcb,contract):
    out={}
    for fp in l.children(pcb,'footprint'):
        labels={v[1]:v[2]for v in l.children(fp,'property')}
        ref=labels['Reference']
        if ref not in REFS:continue
        it=contract[ref]
        assert labels['Trial part']==it['fields']['Trial part']
        assert labels['China code']==it['fields']['China code']
        assert labels['Value']==it['value']and fp[1]==it['footprint']
        origin=(l.get(fp,'at')+[0])[:3]
        centers={}
        for p in l.children(fp,'pad'):
            assert set(l.get(p,'layers'))=={'F.Cu','F.Mask','F.Paste'}
            x,y=l.get(p,'at')[:2]
            u,v=l.get(p,'size')
            assert l.get(p,'net')[0].split('/')[-1]==it['pins'][p[1]]
            assert y==0 and (x>0)==(p[1]=='2')
            assert (str(p[3]),u,v,abs(x))==(('roundrect',.8,.95,.825)if ref=='R5'else('rect',1.,1.2,1.))
            centers[p[1]]=[round(a,6)for a in l.local(origin,x,y)]
        assert set(centers)=={'1','2'}
        dims=[round(2*abs(x)+u,5),v,round(2*abs(x)-u,5)]
        match=all(abs(a-b)<=TOL+1e-9 for a,b in zip(dims,PTFR))
        out[ref]=dict(center_mm_deg=origin,pad_centers_mm=centers,span_width_gap_mm=dims,
            part=labels['Trial part'],code=labels['China code'],ptfr_in_range=match)
    assert set(out)==set(REFS)
    return out


def evaluate(parts,fixed,holes,silk,others):
    with patch.object(l,'PTFR',tuple(parts)):
        pads=l.trial(parts,PTFR)
    link=[]
    if len(parts)==2:
        link=[l.Shape('inner trace','R5_MID',l.LineString([(114.8,89.),(117.,89.)]),.13)]
    candidates=pads+link
    def nearest(obs,any_net=False):
        return l.nearest((a.core.distance(b.core)-a.radius-b.radius,b.label,b.net,a.label)
                         for a in candidates for b in obs if any_net or a.net!=b.net)
    outside=nearest(fixed)
    gap=nearest(candidates+fixed)
    drill=nearest(holes,True)
    ink=nearest([v for v in silk if v.label!='R5'],True)
    court={ref:l.pad(*r['origin'],3.5,1.7)for ref,r in parts.items()}
    d,k,j=min((shape.distance(other),tag,id_)for tag,shape in court.items()
              for id_,other in {**court,**others}.items()if id_!=tag)
    contacts={}
    for pad in pads:
        tracks=link if pad.net=='R5_MID'else [s for s in fixed if s.label.startswith('segment ')]
        ends=[(q,track) for track in tracks if track.net==pad.net for q in track.core.coords
              if pad.core.contains(l.Point(q))]
        assert len(ends)==1
        q,t=ends[0]
        margin=pad.core.boundary.distance(l.Point(q))-t.radius
        assert margin>.0
        contacts[pad.label]=dict(net=pad.net,trace_end_mm=q,copper_beyond_trace_cap_mm=round(margin,6),
                                 pad_center_mm=[round(a,6)for a in pad.core.centroid.coords[0]])
    assert gap['mm']>=.2 and drill['mm']>=.245 and ink['mm']>=.10 and d>0
    return dict(placement=parts,segments_mm=[{'path':list(a.core.coords),'width':2*a.radius}for a in link],
        contacts=contacts,copper=gap,external=outside,hole=drill,remaining_silk=ink,
        courtyard=dict(between=[k,j],gap_mm=round(d,6)),native_drc=False)


def study():
    pcb,it,count=contract()
    board=installed(pcb,it)
    with patch.object(l,'PTFR',('R5',)):
        r5,copper,holes=l.geometry(pcb)
        silk,other=l.outlines(pcb)
    assert r5==SINGLE
    examples={name:evaluate(parts,copper,holes,silk,other)for name,parts in
              [('one',SINGLE),('two',DUAL)]}
    return dict(checked_files=count,installed=board,trial=examples)
