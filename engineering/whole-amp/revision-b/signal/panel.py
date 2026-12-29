"""Compare panel DC isolation at the clean tone controls. Keep all nominal coupling values explicit."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import numpy as np

REV=Path(__file__).resolve().parents[1]
HI=REV.parent/'harness-integration'
sys.path.insert(0,str(HI/'tools'))
import check_clean_tone_block_fault as src
import check_clean_tone_feed as ac

OLD=json.loads(src.RESULT.read_text())
RAIL=OLD['cold_source']['B_PRE_step_V']
LIVE=OLD['warm_common_block_short']['B_EARLY_held_V']
COLD=OLD['cold_C2_already_shorted']
PANELS=['top','bt','bb']
PARTS={'C2':('plate','top',250.e-12),'C3':('tone','bt',100.e-9),'C4':('tone','bb',47.e-9)}
CHOICES={'native':(0,()),'old':(680,()),'220':(220,()),'100':(100,()),'47':(47,()),
         **{f'dual{n}':(n,()) for n in (180,220,270,330,390,470,680)},'treble':(680,('C2',)),'paired':(0,('C2','C3','C4'))}


def bank(variant,fault=None,cold=True,leak=(1.e10,1.e10),spread=1.,transition=1.e-6,trim=(22.e6,22.e6),bleed=10e6,skew=0.,blockscale=1.):
    # Each series element is specified for the full voltage. Leakage in the two parts can differ.
    common,paired=CHOICES[variant]
    cards=[]
    def add(name,lhs,rhs,value,shunt):
        affected=fault==name
        if affected and cold:
            cards.append(f'Vshort {lhs} {rhs} 0')
            return
        cards.append(f'{name} {lhs} {rhs} {value*spread:.14g}')
        if shunt:cards.append(f'R{name} {lhs} {rhs} {shunt:.12g}')
        if affected:
            cards.extend([f'Vctrl ctrl 0 PWL(0 0 .001 0 {.001+transition} 1)',
                 f'Bfault {lhs} {rhs} I=V({lhs},{rhs})*(1e-14+0.1*V(ctrl))'])
    if common:
        if variant.startswith('dual'):
            add('CblockA','plate','half',common*1.e-9*(1+skew),leak[0])
            add('CblockB','half','feed',common*1.e-9*(1-skew),leak[1])
            cards.extend([f'Rtop plate half {trim[0]}',f'Rbot half 0 {trim[1]}'])
        else:
            add('Cblock','plate','feed',common*1.e-9*blockscale,None)
        cards.append(f'Rbleed feed 0 {bleed}')
    else:cards.append('Vdirect plate feed 0')
    for key,(a,b,value) in PARTS.items():
        if a=='plate':a='feed'
        if key in paired:
            mid='node'+key
            add(key+'A',a,mid,2*value,leak[0])
            add(key+'B',mid,b,2*value,leak[1])
        else:
            cards.append('')
            add(key,a,b,value,None)
    return '\n'.join(cards)


def faults(variant):
    common,pair=CHOICES[variant]
    if variant.startswith('dual'):yield from ('CblockA','CblockB')
    elif common:yield 'Cblock'
    for name in PARTS:
        if name in pair:
            for c in 'AB':yield name+c
        else:yield name


def harvest(v,t,origin):
    q=t>=origin
    return {n:dict(min_V=float(min(a[q])),peak_V=float(max(a[q])),max_abs_V=float(max(abs(a[q]))),
                at_ms=float((t[q][np.argmax(abs(a[q]))]-origin)*1.e3),end_V=float(a[-1])) for n,a in v.items()}


def circuit(variant,fault,cold,corner,**kw):
    if cold:
        p=src.Parts(**COLD['selected_voltage_sensitivity' if corner else 'nominal'][0]['parts_ohm_F'])
        d=src.cold_deck(p,RAIL,False)
        a=d.index('Voriginal plate')
    else:
        d=src.warm_deck(LIVE)
        a=d.index('Cblock plate')
    b=d.index('R5 feed tone')
    network=bank(variant,fault,cold,**kw)
    d=d[:a]+network+'\n'+d[b:]
    for row in ['C3 tone bt 100n','C4 tone bb 47n']:
        assert d.count(row)==1
        d=d.replace(row+'\n','')
    return d


def simulate(variant,fault,cold=True,corner=False,precise=False,**options):
    d=circuit(variant,fault,cold,corner,**options)
    nodes=PANELS+['plate','feed','tone']+([] if cold else ['k2'])
    if variant.startswith('dual'):nodes.append('half')
    step=(.25e-3 if precise else .001) if cold else (1.25e-7 if precise else 1.e-6)
    end=6. if cold else .004
    dc,t,v=src.solve(d,nodes,step,end,cold=cold)
    stats=harvest(v,t,0 if cold else .001)
    grid={}
    if not cold:
        ig=5e-6*np.maximum(v['top']-v['k2']+.2,0)**1.5
        grid=dict(peak_A=float(max(ig)),charge_C=float(np.trapezoid(ig,t)))
    return dict(variant=variant,fault=fault,preexisting=cold,corner=corner,options=options,step_s=step,
        deck=sha256(d.encode()).hexdigest(),initial_or_final_dc_V=dc,observed=stats,grid=grid,
        panel_max_V=max(stats[n]['max_abs_V'] for n in PANELS),panel_dc_V=max(abs(dc[n]) for n in PANELS))


def preview():
    for choice in CHOICES:
        worst=0.
        for event in [None,*faults(choice)]:
            q=simulate(choice,event)
            worst=max(worst,q['panel_max_V'])
            print(choice,event,round(q['panel_max_V'],2),round(q['panel_dc_V'],4),flush=True)
        print('worst',choice,worst,flush=True)


if __name__=='__main__':preview()
