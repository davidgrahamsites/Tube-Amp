"""Compare the two LRS cases in the existing Revision B cabinet trial only."""
from pathlib import Path
from hashlib import sha256
import sys,json
D=Path(__file__).resolve().parent
B=D.parents[5]
sys.path.insert(0,str(B/'fit'))
from envelopes import block,boxes,speaker_gap
INPUT=B/'evidence/cabinet.json'
def calculations():
    c=json.loads(INPUT.read_text())
    deep=c['speakers']['Cajun109']
    orig=deep['tuned']['solid']
    assert orig['control24']==[280,120.2,110,380,151.2,193]
    hot=['T1','AUX','OT','tray','Mable']
    def inspect(low,size=(100,31,98),side=False):
        b=block(low,size)
        slots=deep['alternative_side']['solid']if side else orig
        g={k:round(boxes(b,f),5)for k,f in slots.items()if k!='control24'}
        s={k:round(speaker_gap(b,r['speaker']),5)for k,r in c['speakers'].items()}
        return dict(box=list(b),parts=g,speakers=s,min_heat_mm=min(g[k]for k in hot),
                    rear_extra_mm={str(y):round(y-5-b[4],5) for y in (155,160)})
    mounting={'LRS-50-24':dict(case='239A',nominal=[99,82,30],base_row=40.5),
              'LRS-75-24':dict(case='240A',nominal=[99,97,30],base_row=45.5)}
    for p in mounting.values():
        p.update(tolerance=1,base_M3=dict(x=[20.5,75.5],L=3),side_M3=dict(x=[10,84],z=15,L=5))
    old=inspect((280,120.2,110),(100,31,83))
    fixed=inspect((280,120.2,110))
    lowered=inspect((280,120.2,95))
    aligned=inspect((280,120.2,105))
    terminal=inspect((255,120.2,95),(25,31,98))
    side=inspect((426,10,67),(31,98,100),True)
    assert old['parts']['tray']==lowered['parts']['tray']==102
    assert fixed['parts']['tray']==87 and aligned['parts']['tray']==92
    assert lowered['speakers']['Cajun109']==5 and min(terminal['parts'].values())>5
    assert set(k for k,v in side['parts'].items()if v<0)=={'canLow','fuse','door'}
    assert lowered['rear_extra_mm']=={'155':-1.2,'160':3.8}
    print('terminal strip',terminal)
    # Fixed 120.2 depth keeps 5 mm on the deeper Ragin Cajun. No cable volume assumed.
    samples=0
    passes=[]
    for x in range(200,301):
        for z in range(45,121):
            samples+=1
            r=inspect((x,120.2,z))
            if min(r['parts'].values())>=5:
                passes.append((r['min_heat_mm'],x,z))
    cols=[p for p in passes if p[0]>=100]
    best=max(passes)
    print('grid',samples,len(passes),len(cols),best)
    assert (samples,len(passes),len(cols))==(7676,7524,1183)
    assert best==(120.92428,298,76) and not any(v[0]>=150 for v in passes)
    assert 105+45.5==110+40.5 and (95+45.5)-(110+40.5)==-10
    return dict(hardware_verified=False,units='mm',drawings=mounting,aligned=aligned,lead_strip=terminal,original=old,fixed=fixed,lowered=lowered,side=side,
        scans=samples,body_clear=len(passes),heat100=len(cols),heat150=sum(p[0]>=150 for p in passes),
        best=inspect((best[1],120.2,best[2])),
        hashes={str(f.relative_to(B)):sha256(f.read_bytes()).hexdigest()for f in
            (INPUT,B/'fit/envelopes.py',B/'fit/cabinet.py',D/'fit.py')})
if __name__=='__main__':
    output=calculations()
    file=D/'evidence/fit.json'
    if sys.argv[1:]==['--record']:file.write_text(json.dumps(output,indent=1)+'\n')
    assert output==json.loads(file.read_text())

