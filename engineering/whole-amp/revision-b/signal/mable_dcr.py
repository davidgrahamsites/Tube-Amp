"""T05. Use both raw high winding readings without choosing an end or subtracting a contact error."""
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
import json
import sys
import numpy as np
import winding_pair as pair
from winding_pair import ft,rm,E,center
import loose_options as ac
from pair_review import read,sha

OHMS={'B-P1':164.,'B-P2':166.}
K=.00393
POPS={0:((1000,470),(820,)),**pair.POPULATIONS}
ORIG=rm.trial.run_waveform


def fixture(folder,pf,parts):
    if pf:
        return pair.setup(folder,pf,parts)
    data,d=ft.fixture(folder,6)
    assert 'Cport port 0 ' not in d
    base=center.bridge(d,20,1.e10)
    data['scenario']['adjust']={'Lleak':1.e-5}
    sel=list(rm.VALUES)
    sel[5:7]=[sum(p)*1.e-12 for p in parts]
    return data,base,sel


def high_wire(folder,pf,parts,r0,rise,edge,hz,step,corner):
    data,base,sel=fixture(folder,pf,parts)
    sign=2*edge-1
    hot_factor=1+K*rise
    lc={k:x*(1+t*sign) for k,x,t in zip(ft.joint.NAMES,ft.joint.PARTS,[.005,.005,.0025,.0025],strict=True)}
    winding=dict(data['scenario']['adjust'],Rhighcopper=r0,Rlowcopper=.5)
    initial,leg,gain=rm.make(base,corner['before'],20,{**lc,**winding})
    trim=leg-rm.FIXED
    assert 110.6<trim<4359.4 and abs(gain-rm.TARGET)<5.e-5
    trial=base
    warmed=dict(winding,Rhighcopper=r0*hot_factor,Rlowcopper=.5*hot_factor)
    for k,x in {**dict(zip(rm.PARTS,corner['after'],strict=True)),**lc,**warmed}.items():
        trial=rm.replace(trial,k,x)
    rf=rm.RF*(1+ft.THIN*sign)
    rg=rm.FIXED*(1-ft.THIN*sign)+trim*(1-ft.TRACK*sign)
    db=20+sign*ft.BRIDGE_STEP
    trial=rm.replace(rm.trial.set_gain(trial,rg,db),'RLOW2',rf)
    assert f'Rhighcopper winding port {r0*hot_factor:.14g}' in trial
    case=dict(data['scenario'],hz=hz,group='T05 raw resistance',adjust=warmed,n=step)
    cold_hash,hot_hash=map(rm.fixture_hash,[initial,trial])
    key=sha256((hot_hash+str(case)+sha(Path(__file__))+sha(Path(ft.joint.ol.__file__))).encode()).hexdigest()
    f=folder/('mable-dcr-'+key[:22]+'.json')
    if f.is_file():
        q=read(f)
        assert q['key']==key and q['cold_hash']==cold_hash
        return q
    data={}
    def measure(*args,**kwargs):
        t,w,deck,solver=ORIG(*args,**kwargs)
        target=(17.+np.arange(8192)/8192)/hz
        for prefix,x,y,name in [('low','fp','aftercu','Rlowcopper'),('high','winding','port','Rhighcopper')]:
            z=np.interp(target,t,w[x]-w[y])
            rms=float(np.sqrt(np.mean(z*z))/warmed[name])
            data[prefix]=dict(ohm=warmed[name],rms_A=rms,watt=warmed[name]*rms*rms)
        return t,w,deck,solver
    with patch.object(rm.trial,'run_waveform',measure):
        result=ft.joint.ol.process(trial,case)
    # The legacy estimate always divides the low-side drop by 0.5 ohm.
    # Replace it with the integral using the actual trial resistance at both windings.
    assert abs(result['estimated_copper_W']-data['low']['watt']*hot_factor-data['high']['watt'])<1.e-8
    peak=result['JR1']['fundamental_Vpk']
    lo,hi=result['window_Vpk']
    assert abs(result['signed_margin_V']-min(peak-lo,hi-peak))<1.e-9
    row=dict(key=key,cold_hash=cold_hash,hot_hash=hot_hash,pF=pf,initial_ohm=r0,warm_K=rise,
        capacitors_pF=parts,hz=hz,n=step,side=['low','high'][edge],trim_ohm=trim,adjusted_Vrms=gain,
        corner=corner,bridge_dB=db,LC=lc,leak_H=warmed['Lleak'],winding=data,peak_V=peak,limits_V=[lo,hi],
        margin_V=result['signed_margin_V'],winding_W=sum(x['watt'] for x in data.values()),
        transient_hash=result['transient_sha256'],peak_high_A=result['peak_high_A'],
        primary_leg_A=result['primary_leg_Arms'],last_cycle_change_V=result['JR1']['last_cycle_change_V'],
        harmonic_pct=result['JR1']['harmonics_2to10_percent'],max_step_s=result['last_max_step_s'])
    f.write_text(json.dumps(row,allow_nan=False))
    return row


def run(folder):
    low=ac.loose.RLO
    assert low==.5 and ac.loose.RHI==172.5
    source=Path('brain/feedback/events.json')
    fb={r['id']:r for r in read(source)['events']}
    raw={i:fb[i]['quote'] for i in ('FB-396','FB-397','FB-398','FB-399')}
    assert '.164' in raw['FB-396'] and '.166' in raw['FB-397'] and '.331' in raw['FB-398']
    cases=[]
    bounds={}
    for pf,parts in POPS.items():
        info,base,noms=fixture(folder,pf,parts)
        ll=info['scenario']['adjust']['Lleak']
        for r0 in OHMS.values():
            with patch.object(ac.loose,'RHI',r0):
                loaded=ac.solve(ac.circuit(ll,pf,True))
                one=ac.solve(ac.circuit(ll,pf,False))
                for hz in ac.FREQ:
                    analytical=ac.by_hand(hz,ll,pf)[3]
                    assert abs(loaded[hz][1]/one[hz][0]-analytical)<1.e-8
                    bounds[f'{pf}-{r0:g}-{hz}']=dict(gain=abs(analytical),angle_deg=float(np.angle(analytical,deg=True)))
        for hz in [20000,1000,20]:
            screen=ft.endpoints(noms,hz,.0025)
            assert screen['count']==524288
            for r0 in OHMS.values():
                for edge in (0,1):
                    rows=[]
                    for rise in (0.,30.,60.):
                        for step in ([1200,2400] if hz==20000 else [1200]):
                            z=high_wire(folder,pf,parts,r0,rise,edge,hz,step,screen['extremes'][edge])
                            rows.append(z)
                            print('mable_dcr.py',pf,hz,r0,edge,rise,step,z['margin_V'],z['winding_W'],flush=True)
                    assert len(set(q['trim_ohm'] for q in rows))==1
                    cases.extend(rows)
    assert len(cases)==len(set(x['key'] for x in cases))==144
    summary={}
    for x in cases:
        if x['hz']==20000 and x['n']!=2400:continue
        key=f"{x['pF']}-{x['initial_ohm']:g}-{x['warm_K']:g}"
        summary.setdefault(key,[]).append(x)
    result={k:dict(six=len(rows),minimum_margin_V=min(t['margin_V'] for t in rows),
             maximum_W=max(t['winding_W'] for t in rows),misses=sum(t['margin_V']<0 for t in rows))
             for k,rows in summary.items()}
    assert all(d['six']==6 for d in result.values())
    deps=[Path(z.__file__) for z in (pair,center,rm,ft,ac,ft.joint.ol)]+[Path(__file__),E/'loose-match.json']
    out=dict(readings=raw,hardware_verified=False,release=False,measured_high_ohm_input=OHMS,probe_correction=False,
       loose= bounds,coefficient_per_K=K,inputs={p.name:sha(p) for p in deps},rows=cases,envelopes=result)
    (E/'mable-dcr.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
