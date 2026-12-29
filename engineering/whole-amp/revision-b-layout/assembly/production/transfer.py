"""Compare KiCad placements, drill hits and IPC record counts to design inputs."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import csv,json,warnings,re,math
from gerbonara import ExcellonFile
import shapely as sh
from catalog import parts
from films import read,line
from plot import EVIDENCE

VIEWS=dict(Main_B='main',Main_P1='direct',Panel_P1='panel',PowerControl_B='power',PowerControl_P1='power',Reverb_B='reverb',T05_Return='return')
P1=['Main_P1','Panel_P1','PowerControl_P1','Reverb_B']
def coordinates(d,b):
    with (d/'points.csv').open() as f:
        pts=list(csv.DictReader(f))
    native={v.ref:v for v in b.footprints}
    plan={r for r,x in parts(VIEWS[d.name]).items()if x['kind']!='land'}
    placed={r['Ref']for r in pts}
    assert len(placed)==len(pts) and placed==plan,(d.name,plan-placed,placed-plan)
    counts=Counter()
    for r in pts:
        q=native[r['Ref']]
        assert r['Side']==q.side and abs(q.x-float(r['PosX']))<.00001 and abs(q.y+float(r['PosY']))<.00001,(q.ref,q.x,q.y,r)
        assert abs((q.angle-float(r['Rot'])+180)%360-180)<.00001
        counts[q.side]+=1
        counts['pin' if any(a.kind=='thru_hole' for a in q.pads)else 'surface']+=1
    return dict(records=len(pts),by_type=counts,omitted=sorted(native.keys()-placed),sha256=sha256((d/'points.csv').read_bytes()).hexdigest())

def drills(d,b,n):
    summary={}
    for plated,tag in [(True,'PTH'),(False,'NPTH')]:
        path=d/(d.name+'-'+tag+'.drl')
        text=path.read_text()
        assert 'METRIC\n'in text and '\n%\nG90\n'in text and 'G91'not in text
        assert 'TF.FileFunction,'+('Plated' if plated else 'NonPlated')+f',1,{n},'+tag in text
        with warnings.catch_warnings(record=True) as log:
            warnings.simplefilter('always')
            holes=ExcellonFile.open(path).objects
            assert all('G90 header statement found after end of header'in str(w.message)for w in log),log
        def expected():
            if plated:
                for v in b.vias:yield v.x,-v.y,v.drill,0,0
            for q in b.pads():
                if q.kind!=('thru_hole'if plated else 'np_thru_hole'):continue
                dx,dy=0,0
                if not plated and q.shape=='oval':
                    assert min(q.size)==q.drill and abs(q.angle%90)<1e-5
                    dx,dy=[s-q.drill for s in q.size]
                    if round(q.angle/90)%2:dx,dy=dy,dx
                yield q.x,-q.y,q.drill,dx,dy
        def plotted(a):
            if type(a).__name__=='Flash':
                return a.x,a.y,a.aperture.diameter,0,0
            assert type(a).__name__=='Line'
            return (a.x1+a.x2)/2,(a.y1+a.y2)/2,a.aperture.diameter,abs(a.x2-a.x1),abs(a.y2-a.y1)
        items=list(expected())
        worst=0
        for h in holes:
            record=plotted(h)
            index,= [i for i,p in enumerate(items)if all(abs(x-y)<.00101 for x,y in zip(p,record))]
            worst=max(worst,max(abs(x-y)for x,y in zip(items.pop(index),record)))
        assert not items,(tag,d.name,items[:3])
        summary[tag]=dict(total=len(holes),slots=sum(type(h).__name__=='Line'for h in holes),max_error=round(worst,7),
           absolute_G90_after_header=len(log))
    ipc=Counter(s[:3] for s in (d/'test.net').read_text().splitlines()if s and s[0].isdigit())
    expected=sum(bool(p.number)and p.kind in ('smd','connect') for p in b.pads())
    assert ipc==Counter({'317':summary['PTH']['total'],'367':summary['NPTH']['total'],'327':expected,'999':1}),(d.name,ipc,expected)
    return dict(drills=summary,ipc_counts=ipc)

def layers(d,b,count):
    job=json.loads((d/(d.name+'-job.gbrjob')).read_bytes())
    spec=job['GeneralSpecs']
    assert spec['LayerNumber']==count and spec['ProjectId']['Name']==d.name
    info={v['Path']:v['FileFunction']for v in job['FilesAttributes']}
    assert len(info)==count+7 and {p.name for p in d.glob('*.gbr')}==set(info)
    assert sum(v.startswith('Copper,')for v in info.values())==count
    for path,kind in info.items():
        with (d/path).open() as stream:head=stream.read(900)
        # Job and layer files use different standard spellings. Preserve side and plating.
        expected=kind.replace('SolderPaste,','Paste,').replace('SolderMask,','Soldermask,')
        if kind=='Profile':expected='Profile,NP'
        assert all(s in head for s in ('%MOMM*%','%FSLAX46Y46*%','%TF.SameCoordinates,Original*%','%TF.FileFunction,'+expected+'*%')),(d,path,kind)
    outlines=[]
    for obj in read(d,'Edge_Cuts'):
        for a in obj.to_primitives('mm'):
            outlines.append(sh.affinity.scale(line(a),1,-1,origin=(0,0)))
    border=sh.union_all(outlines)
    error=border.hausdorff_distance(b.edge.boundary)
    assert error<.015,(error,d.name)
    return dict(copper=count,gerbers=len(info),functions=info,outline_max_mm=round(error,6),
       revision=spec['ProjectId']['Revision'],kiCad=job['Header']['GenerationSoftware']['Version'])
