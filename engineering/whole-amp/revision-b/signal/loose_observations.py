"""Show only the cited loose-transformer readings. Keep a predicted load out of the measured field."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import math
import loose_meter

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence/loose-observations.js'
LEDGER=ROOT.parents[2]/'brain/feedback/events.json'


def source(events,key):
    item=events['FB-'+str(key)]
    assert item['authority']=='user'
    return item['quote']


def parallel(a,b):
    assert min(a,b)>0 and math.isfinite(a+b)
    v=a*b/(a+b)
    assert abs(v-1/(1/a+1/b))<1.e-12
    return v


def result(events):
    names=[398,402,403,405,406,407,408,410,411,413,414,415,416,417,418,419,420,421,422,423,424,425]
    src={str(n):source(events,n) for n in names}
    assert '164.1' in src['407'] and '164.2' in src['407']
    assert '00.3' in src['402'] and 'wrong' in src['413']
    assert abs(float(src['398'])*1000-331.)<.0001
    assert abs(float(src['410'])-.9)<.0001 and abs(float(src['414'])-.6)<.0001
    assert '00.6' in src['411'] and '00.7' in src['411']
    p1=[164.1,164.2]
    p2=float(src['408'])
    v=[float(src[k]) for k in ('416','417')]
    assert v==[99.5,99.4] and p2==166.9
    gap=p2-max(p1)
    assert abs(gap-2.7)<.00001
    trials=[parallel(*v),parallel(*v[::-1])]
    assert trials[0]==trials[1]
    r=trials[0]
    pair=float(src['418'])
    assert pair==49.7 and abs(pair-r)<.05 and src['419'].splitlines()==['KNSHCA','272J2000V','MMKP2']
    cap=float(src['420'])
    assert cap==2.57
    empty=float(src['421'])
    assert empty==.01 and src['422'].startswith('2.57 ') and float(src['423'])==cap
    assert '2.58' in src['424'] and '2.57' in src['424'] and 'mostly 2.58' in src['424']
    assert '4 and 5' in src['425'] and '2.59' in src['425']
    displays=[[cap,cap],[cap],[2.57,2.58],[2.59],[2.59]]
    capacitors=[dict(label=f'C{j}',raw_nF=v,if_additive_nF=[round(x-empty,2) for x in v],
                limits_nF=[float(x) for x in [loose_meter.bound(min(v),2.5,3,.01)[0],
                                              loose_meter.bound(max(v),2.5,3,.01)[1]]],
                events=e) for j,(v,e) in enumerate(zip(displays,[[420,422],[423],[424],[425],[425]],strict=True),1)]
    assert min(capacitors[0]['if_additive_nF'])<2.565<min(displays[0])
    assert capacitors[3]['limits_nF'][0]<2.565<capacitors[3]['limits_nF'][1]
    assert capacitors[3]['limits_nF']==capacitors[4]['limits_nF']
    bench=dict(date='December 26, 2026',sample='Mable MATR0206 · B+, P1, P2',
        meter='DT9205A · 200 Ω · pointed tips on upper contacts',p1_ohm=p1,p2_ohm=p2,
        series_ohm=331.,probes_ohm=.3,low_ohm=.9,first_ohm=[.6,.7],second_ohm=.6,
        resistors_kohm=v,parallel_kohm=pair,capacitor_mark=src['419'].splitlines(),capacitance_nf=cap,capacitor_trials=capacitors,empty_socket_nf=empty,chosen_capacitor=None)
    return dict(bench=bench,meter_trial=loose_meter.compare(bench),
        calculation=dict(full_ohm=[round(p+p2,1) for p in p1],gap_ohm=round(gap,2),equal_limit_ohm=round(gap/2,3),
          low_ohm=round(float(src['410'])-.3,2),predicted_kohm=r,percent_from_50=100*(r/50-1),parallel_diff_ohm=1000*(pair-r),limit_kohm=round(min(50.5-pair,pair-49.5),5)),
        events=src,ledger='../../../brain/feedback/events.json',source_hash=sha256(Path(__file__).read_bytes()).hexdigest(),
        selected=None,loaded_gain=None,hardware_approved=False,release=False)


def main(write=False):
    events={v['id']:v for v in json.loads(LEDGER.read_text())['events']}
    z=result(events)
    body='window.MATR0206_READINGS='+json.dumps(z,ensure_ascii=False,allow_nan=False,indent=1)+';\n'
    if write:OUT.write_text(body)
    else:assert OUT.read_text()==body
    print('loose_observations.py',z['calculation'],'current selection',z['selected'])


if __name__=='__main__':main('--write' in sys.argv)
