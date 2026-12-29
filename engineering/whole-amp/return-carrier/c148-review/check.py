"""Inspect the sealed H pads and compare centered, translated and tolerance cases in millimeters."""
from pathlib import Path
from itertools import product
from hashlib import sha256
import json,sys
import numpy as np
from math import pi, sqrt

HERE=Path(__file__).resolve().parent
H=HERE.parent/'feedback-layout'
E=H/'evidence'
OUT=HERE/'evidence/results.json'
REG=HERE/'dimensions.json'
read=lambda p:json.loads(p.read_text())
sha=lambda p:sha256(p.read_bytes()).hexdigest()

def source():
    seal=read(E/'seal.json')
    for folder,key in [(H/'board','files'),(E,'evidence')]:
        assert all(sha(folder/f)==s for f,s in seal[key].items())
    part=read(E/'identity.json')['components']['C148']
    plate=read(E/'placement.json')['C148']
    body=read(REG)
    assert part['fields']['Trial part']==read(E/'34318.json')['model']==body['part']
    assert part['fields']['China code']=='C33353'
    assert part['pins']=={'1':'COMP','2':'GND'}
    assert part['footprint']=='Capacitor_SMD:C_0603_1608Metric'
    board=(H/'board/T05_Return.kicad_pcb').read_text()
    fp,=[f.split('\n\t)')[0] for f in board.split('(footprint "')[1:] if '(property "Reference" "C148"' in f]
    assert fp.startswith(part['footprint']+'"') and '(layer "B.Cu")' in fp
    assert '(pad_to_mask_clearance 0)' in board and not any(w in fp for w in ('solder_mask_margin','solder_paste_margin'))
    assert fp.count('(layers "B.Cu" "B.Mask" "B.Paste")')==2
    p,n=plate['pads']
    assert p[3:]==n[3:] and p[2]==n[2] and p[-2:]==[0,0]
    length,width,radius=p[3:6]
    pitch=abs(p[1]-n[1])
    assert fp.count(f'(size {length} {width})')==2 and fp.count('(roundrect_rratio 0.25)')==2
    assert abs(radius-.25*min(length,width))<1.e-7
    return body,dict(size=[length,width],gap=round(pitch-length,6)),dict(
        revision='T05-H',side='B',part=part,position=plate,
        board_sha256=seal['files']['T05_Return.kicad_pcb'],seal_sha256=sha(E/'seal.json'),
        dimensions_sha256=sha(REG),calculator_sha256=sha(Path(__file__)),
        plot_checks=read(E/'apertures.json')['plotted_shapes'])

def study(reg,land):
    # For one pad, x increases away from the center. Mirroring x handles the opposite pad.
    d,b=land['size']
    g=land['gap']
    inner=g/2
    outer=inner+d
    radius=.25*min(d,b)
    area=d*b-(4-pi)*radius**2
    L,W,T,B=[reg[key] for key in ('length','width','thickness','termination_band')]
    offsets=reg['translation']
    def overlap(l,w,band,x,y,N):
        # Bound the rectangular terminal by the rounded land. Integrate vertical strips.
        hi=min(outer,l/2+x)
        lo=max(inner,l/2+x-band)
        assert hi>lo
        u=lo+(np.arange(N)+.5)*(hi-lo)/N
        z=np.maximum(np.maximum(inner+radius-u,u-outer+radius),0.)
        h=b/2-radius+np.sqrt(np.maximum(0.,radius*radius-z*z))
        dy=np.maximum(0,np.minimum(h,y+w/2)-np.maximum(-h,y-w/2))
        return float(dy.mean()*(hi-lo))
    # Recheck against a full-land cover. No credit for adhesive or a solder fillet.
    assert abs(overlap(2*outer,2*b,d,0,0,16384)-area)<1e-6
    rows={}
    for key,shifts in [('centered',[0]),('translated',offsets)]:
        tests=list(product(L,W,B,shifts,shifts))
        data=[overlap(*args,1024) for args in tests]
        delta=max(abs(v-overlap(*args,4096)) for args,v in zip(tests,data))
        assert delta<2e-6
        rows[key]=dict(per_terminal_cases=len(tests),minimum_area_mm2=min(data),
             smallest_case_L_W_band_x_y=list(tests[data.index(min(data))]),max_refinement_error_mm2=delta,
             minimum_fraction=min(a/(args[1]*args[2]) for a,args in zip(data,tests)),
             maximum_area_mm2=max(data),toe_mm=[outer-L[2]/2-max(shifts),outer-L[0]/2-min(shifts)])
    nominal=overlap(L[1],W[1],B[1],0,0,4096)
    toe=outer-L[1]/2
    return dict(size_mm=[d,b],pitch_mm=g+d,gap_mm=g,span_mm=2*outer,radius_mm=radius,
        toe_nominal_mm=toe,side_per_edge_nominal_mm=(b-W[1])/2,
        nominal_legacy_comparison=2*W[1]/3<b<W[1] and 2*T[1]/3<toe<T[1],
        exposed_area_each_mm2=area,nominal_overlap_mm2=nominal,
        nominal_terminal_fraction=nominal/(B[1]*W[1]),**rows)

def run():
    reg,h,info=source()
    designs={'H':h,**reg['comparisons']}
    results={k:study(reg,v) for k,v in designs.items()}
    actual=results['H']
    for key,r in results.items():
        r['aperture_change_percent']=100*(r['exposed_area_each_mm2']/actual['exposed_area_each_mm2']-1)
        r['end_to_H_courtyard_mm']=(info['position']['area'][2]-info['position']['area'][0]-r['span_mm'])/2
        assert r['nominal_legacy_comparison']==(key!='H')
    # The center of the narrow trial covers 0.30 mm of the 0.65 mm pad width.
    assert abs(results['same_gap']['nominal_overlap_mm2']-.195)<1e-6
    assert results['same_gap']['translated']['minimum_area_mm2']<actual['translated']['minimum_area_mm2']
    assert abs(results['same_gap']['translated']['minimum_area_mm2']-results['short_gap']['translated']['minimum_area_mm2'])<1e-6
    lower=reg['length'][-1]+4*reg['thickness'][-1]/3
    upper=reg['length'][0]+2*reg['thickness'][0]
    assert abs(lower-upper)<1e-9
    return dict(source=info,patterns=results,strict_span_lower_mm=lower,strict_span_upper_mm=upper,
        scope='2D projected overlap. No solder flow, tilt, flex, mask error or placement probability. The new patterns are comparisons only.',
        order=False,release=False,hardware_verified=False)
if __name__=='__main__':
    assert __debug__
    data=run()
    if sys.argv[1:]==['--record']:
        OUT.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    assert json.loads(OUT.read_text())==data
    for k,r in data['patterns'].items():
        print(k,{x:round(r[x],7) for x in ('nominal_overlap_mm2','nominal_terminal_fraction','aperture_change_percent','exposed_area_each_mm2')},r['translated'])

