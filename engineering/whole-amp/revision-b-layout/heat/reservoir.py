"""Compare electrical reservoir heating and separate case-to-air trials for C29 and C30."""
import sys
import json
from pathlib import Path
from math import pi
import numpy as np
from positions import positions,sha,E,read

CANS=('C29','C30')
PART='600MXH56MEFCSN22X35'
ESR={'.50 trial':.5,'5.92 trial':5.92,'low C trial':.25/(2*pi*120*44.8e-6)}
DIAM_CM=2.2
BODY_CM=3.5
S=pi*DIAM_CM*(BODY_CM+DIAM_CM/4)
BETA=.0023*S**(-.2)
G=BETA*S
ALPHA=1.3
RATE=.65
MIN_K=.80


def inputs(row):
    x=row['windows'][-1]
    a,b=[x['cards'][ref] for ref in CANS]
    assert a['value']==b['value']=='56u'
    assert a['nodes']==b['nodes'] and abs(a['rms_A']-b['rms_A'])<1.e-9
    current=a['rms_A']
    assert abs(a['mean_A'])<max(.01*current,.0005)
    leak=[x['cards']['Rleakcan'+u]['mean_W'] for u in 'AB']
    return dict(mode=row.get('profile','reference'),steps=row['steps'],line_V=row['line_V'],
        terminal_rms_V=a['rms_V'],terminal_mean_V=a['mean_V'],terminal_rms_A=current,
        terminal_peak_A=a['peak_A'],leakage_W=leak,
        series={name:dict(ohm=r,W=current**2*r,case_dT=current**2*r/G,core_dT=ALPHA*current**2*r/G)
                for name,r in ESR.items()},
        rating_fraction=current/RATE,minimum_factor_fraction=current/(RATE*MIN_K),
        one_branch_fraction=current*2/(RATE*MIN_K))


def solve(reference,original,thermal,electrical,rlead,g):
    # A dry run of the solved pad-response matrix. Leave all other power fixed.
    # Solve each can surface and its pad distribution simultaneously.
    #   x = b + R (q - q0)    q = (s - x) / rlead    g*s + q = W
    #   x is mean pad rise, s is can surface rise. q > 0 heats the pads.
    assert g>0 and rlead>0
    c0=reference-thermal@original
    c=np.eye(2)*(1+g*rlead)+g*thermal
    q=np.linalg.solve(c,electrical-g*c0)
    pad=c0+thermal@q
    body=pad+q*rlead
    assert min(pad)>-1.e-6 and min(body)>-1.e-6
    assert max(abs(g*body+q-electrical))<1.e-9
    # Independent four-node system with the thermal coupling on the left.
    eye=np.eye(2)
    b=np.block([[eye+thermal/rlead,-thermal/rlead],[-eye/rlead,eye*(1/rlead+g)]])
    second=np.linalg.solve(b,np.r_[c0,electrical])
    assert max(abs(np.r_[pad,body]-second))<1.e-6
    return pad,body,q


def compare(rec,matrix):
    details=[rec['parts'][ref] for ref in CANS]
    rail=np.array([x['A'] for x in details])
    leakage=np.array([x['inputs']['leakage_W'] for x in details])
    source=np.array([x['W'] for x in details])
    assert max(abs(source-(rail**2*.5+leakage)))<1.e-10
    assert rec['condition']['identifier']=='target' and not rec.get('event')
    air=rec['condition']['air']
    rep=source*rec['condition']['to_board']
    base=np.array([rec['land_C'][ref]['mean_C']-air for ref in CANS])
    assert min(base-matrix@rep)>-1.e-4
    rows=[]
    for title,r in ESR.items():
        for split in (.4,.5,.6):
            i=rail.sum()*np.array([split,1.-split])
            assert abs(i.sum()-rail.sum())<1.e-8
            pw=r*i*i+leakage
            for lead in [5.,30.,120.]:
                for scale in (.5,1.):
                    pad,case,dump=solve(base,rep,matrix,pw,lead,G*scale)
                    rows.append(dict(assumption=title,esr_ohm=r,lead_K_W=lead,current_share_C29=split,
                        surface_fraction=scale,heat_W=pw.tolist(),pad_C=(air+pad).tolist(),
                        case_C=(air+case).tolist(),to_pads_W=dump.tolist(),to_air_W=(case*G*scale).tolist()))
    return dict(index=rec['input']['index'],line_V=rec['input']['line_V'],air_C=air,
        before_pad_C=(air+base).tolist(),original_to_pads_W=rep.tolist(),trials=rows)


def run(only=False):
    refs=positions()
    assert all(refs['power/'+k]['mpn']==PART for k in CANS)
    files=[f for f in E.glob('loss-*.json') if f.stem.split('-')[1] in ('clean','quiet','drive','half','waves')]
    files.sort()
    data={p.stem:inputs(read(p)) for p in files}
    assert data
    check=solve(np.array([16.,14.]),np.zeros(2),np.array([[25.,4.],[4.,21.]]),np.array([.15,.16]),30.,G)
    assert max(check[2])<0
    print('reservoir.py',S,BETA,G,len(files),'largest trial ripple',max(k['terminal_rms_A'] for k in data.values()),flush=True)
    print('220 V',data['loss-waves-220-128']['series'],flush=True)
    if only:return
    assert all(f'loss-waves-{k}-128' in data for k in [108,120,132,198,220,235.4,242])
    source=E/'thermal-responses.json'
    files.append(source)
    t=read(source)
    assert t['grid_mm']==1 and t['reciprocal_error_K_W']<1.e-5
    ids=[t['order'].index(['power',k]) for k in CANS]
    matrix=np.array([[t['rows'][k]['lands_K_W'][j] for k in ids] for j in ids])
    assert max(abs(matrix-matrix.T).ravel())<1.e-5 and min(np.linalg.eigvalsh(matrix))>0
    cases=[]
    for idx in (272,102,325,453):
        f=E/('thermal-target-1-'+str(idx)+'.json')
        files.append(f)
        cases.append(compare(read(f),matrix))
    rec=dict(inputs={f.name:sha(f) for f in [*files,Path(__file__),E/'b1-positions.csv']},
        part=PART,terminals=CANS,rate_120Hz_A=RATE,minimum_frequency_factor=MIN_K,
        exposed_cm2=S,diameter_cm=DIAM_CM,body_cm=BODY_CM,beta_W_cm2_K=BETA,surface_W_K=G,
        core_ratio=ALPHA,pad_K_W=matrix.tolist(),assumptions='Fixed electrical waveform. Board pads with external case and lead coupling. Exposed side and top. No claim about life, core temperature or low frequency coverage.',
        windows=data,coupled=cases,hardware_verified=False,release=False)
    print('C29 and C30 K/W',matrix.tolist(),'case span',min(min(tr['case_C']) for c in cases for tr in c['trials']),
          max(max(tr['case_C']) for c in cases for tr in c['trials']))
    (E/'reservoir-heat.json').write_text(json.dumps(rec,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run('--sample' in sys.argv)
