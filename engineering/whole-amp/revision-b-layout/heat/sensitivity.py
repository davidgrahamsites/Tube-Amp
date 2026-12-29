"""Independent thermal sensitivities for parts without a simultaneous operating current."""
from pathlib import Path
from math import sqrt,pi
import numpy as np
import json
import sys
from positions import E,read,sha,positions,geometry,ohm

FIXED={'C202','C209','C241','C242','C212'}
WET={'C630','C631'}
TRANS={'C220':('BRK_SLEW',1.),'C301':('DB_CH',5.25),'C311':('DB_REV',5.25),
       'C321':('RESET_CT',1.),'C632':('WET_TARGET',5.)}
PARK={'R642':'PARK_P','R643':'PARK_M','R644':'PARK_BIAS'}
CANS={'C204','C207','C211','C214','C222','C616','C617'}
REFERENCE=.010
HZ=(100,1000,20000)


def farad(x):
    token=x.split()[0]
    value=float(token[:-1])*{'u':1e-6,'n':1e-9,'p':1e-12}[token[-1]]
    assert 1.e-12<=value<.001
    return value


def ac(f,c,r,series):
    z=series+r+1/(2j*pi*f*c)
    a=REFERENCE/z
    receive=REFERENCE*a.conjugate()
    square=abs(a)**2
    assert abs(receive.real-(r+series)*square)<1.e-14
    return dict(f_Hz=f,V_rms=REFERENCE,ESR_ohm=r,A_rms=abs(a),W=r*square,
            terminal_V=abs(REFERENCE-series*a),lead_W=series*square)


def groups(refs,parts,netlist):
    out={}
    for ref in sorted(refs):
        v=parts[ref]
        nodes=netlist[ref]
        if ref in PARK:
            assert PARK[ref] in nodes
            r=ohm(v['value'])
            volts=.010 if ref!='R644' else 1.
            assert r==(1.e6 if ref=='R644' else 1000.)
            out[ref]=dict(kind='park',ohm=r,trial_V=volts,trial_A=volts/r,W=volts**2/r)
        elif ref in TRANS:
            node,step=TRANS[ref]
            assert node in nodes
            c=farad(v['value'])
            # One complete settled resistive charge and discharge per second. Attribute the whole path loss
            # to this pad pair only for a location stress. The capacitor itself normally takes a fraction.
            out[ref]=dict(kind='edge',cap_F=c,trial_step_V=step,stored_J=c*step*step/2,
                         cycle_J=c*step*step,cycles_s=1.,W=c*step*step)
        else:
            rails=set(nodes)-{'GND','DRIVE_REF'}
            assert len(rails)==1
            rail=next(iter(rails))
            assert rail in ('+12V','+5V','+15V','-15V','U5_FILTERED_IN','U5_OUT','VREF5','BRK_OUT','U4_COMP')
            c=farad(v['value'])
            feed=0.
            if ref=='C240':
                assert rail=='U4_COMP' and set(netlist['R244'])=={'U4_ILIM','U4_COMP'}
                feed=ohm(parts['R244']['value'])
                assert feed==976.
                rail='U4_ILIM'
            trials=[ac(hz,c,r,feed) for r in ((.5,.1,2.,5.) if ref in CANS else (.1,.01,.5,1.)) for hz in HZ]
            out[ref]=dict(kind='ripple',cap_F=c,feed_ohm=feed,rail=rail,rows=trials,W=trials[2]['W'])
    return out


def additional(open_parts,wet,bypass):
    parts={}
    for ref in sorted(WET):
        test=wet['independent'][ref]
        parts[ref]=dict(kind='wet',W=test['trial_W'],inputs=test,model_only_W=test['maximum_response_W'])
    for ref in sorted(FIXED):
        result=[x for x in bypass['rows'] if x['film_ohm']==.1 and x['can_ohm']==.5]
        assert len(result)==4
        worst=max(result,key=lambda x:x['extra_W'][ref])
        parts[ref]=dict(kind='bridge',W=worst['extra_W'][ref],index=worst['index'])
    assert set(parts)<open_parts
    return parts


def response(data,coeff):
    ids=[i[1] for i in coeff['order']]
    t=np.array([q['lands_K_W'] for q in coeff['rows']])
    assert t.shape==(430,430) and t.min()>-1.e-6
    for k,row in data.items():
        i=ids.index(k)
        own=float(t[i,i])
        j=int(t[i].argmax())
        row.update(own_K_W=own,ref_at_max=ids[j],max_K_W=float(t[i,j]),
                   own_rise_K=own*row['W'],max_rise_K=float(t[i,j])*row['W'],watts_for_1K=1/own)
        if row['kind']=='ripple':
            for q in row['rows']:
                q['V_for_1K']=q['V_rms']/sqrt(q['W']*own)
    report=[]
    for index in range(12):
        r={}
        for k,row in data.items():
            if row['kind']!='ripple':continue
            q=row['rows'][index]
            r[k]=q['W']
            if k=='C240':r['R244']=q['lead_W']
        assert len(r)==39
        vec=np.array([r.get(k,0.) for k in ids])
        y=vec@t
        assert np.isfinite(y).all()
        hot=int(np.argmax(y))
        report.append(dict(row=index,f_Hz=q['f_Hz'],total_W=float(vec.sum()),by_ref_W=r,ref=ids[hot],
                            max_pad_rise_K=float(y[hot]),all_for_1K_V=REFERENCE/sqrt(y[hot])))
    return report


def run():
    deps=[Path(__file__),E/'b1-positions.csv',E/'thermal-responses.json',E/'power-geometry.json',
          E/'reverb-geometry.json',E/'bypass-ripple.json',E/'wet-ripple.json',E/'thermal-target-1-272.json']
    original=read(deps[-1])['parts']
    assert len(original)==430
    open_parts={k for k,v in original.items() if v['type']=='open'}
    assert len(open_parts)==53 and sum(k.startswith('C') for k in open_parts)==50
    parts={v['ref']:v for v in positions().values() if v['kind']!='mount'}
    netlist={k:[p[1] for p in geometry(parts[k]['board'])[k]['pads']] for k in open_parts|{'R244'}}
    extra=additional(open_parts,read(deps[-2]),read(deps[-3]))
    data=groups(open_parts-set(extra),parts,netlist)
    data.update(extra)
    assert len(data)==53 and set(data)==open_parts
    for k,v in data.items():
        assert v['W']>=0
        v.update(pads=netlist[k],board=parts[k]['board'],mpn=parts[k]['mpn'])
    trials=response(data,read(deps[2]))
    bank={k:v for k,v in data.items() if v['kind']=='ripple'}
    assert len(bank)==38 and CANS.issubset(bank)
    d=dict(inputs={p.name:sha(p) for p in deps},positions=data,ac=trials,hardware_verified=False,release=False,
       scope='Separate from the amplifier total. Inject the entire comparison loss into the two pads. Use a 1 K response to normalize thermal leverage only. Exclude leakage, package hot spots, common wiring, self-resonance and supplier limits.')
    (E/'sensitivity.json').write_text(json.dumps(d,allow_nan=False,separators=(',',':'))+'\n')
    for r in trials:print('sensitivity.py',r['row'],r['f_Hz'],r['total_W'],r['max_pad_rise_K'],r['ref'])


if __name__=='__main__':run()
