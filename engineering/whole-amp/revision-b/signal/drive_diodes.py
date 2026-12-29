"""Compare the drive stage alone, including diode conduction at large input."""
from pathlib import Path
from hashlib import sha256
import sys
import json
import numpy as np
import drive_guard as old
from drive_guard import d,f
from itertools import product

# Count semiconductor junctions. Two junctions form one physical BAV199.
CHOICES=[(0,0),(2200,0),(1000,2),(2200,2),(2200,4)]


def guard(folder,deck,rs,junctions):
    if rs:deck=old.protection(deck,rs,0)
    if not junctions:return deck
    assert junctions in (2,4)
    network=folder/'BAV199'
    checkpoint=json.loads((f.OUT.parents[1]/'simulation/mable-parallel-108-rating.json').read_text())
    assert sha256(network.read_bytes()).hexdigest()==checkpoint['vendor_model_sha256']['BAV199']
    deck+=f'.include "{network}"\n'
    a='DR_G2'
    for i in range(junctions):
        b=f'j{i+1}'
        deck+=f'Dprotect{i+1} {a} {b} DI_BAV199\n'
        a=b
    return deck+f'Rmonitor {a} DR_K2 .01\n'


def measure(x,rs,j,step,end,opts):
    nodes=d.PANEL+d.PROBES+(['d_peak'] if rs else [])+[f'j{i+1}' for i in range(j)]
    _,t,z=d.src.solve(x,nodes,step,end)
    z['grid']=z['dr_g2']-z['dr_k2']
    i=(z[f'j{j}']-z['dr_k2'])/.01 if j else np.zeros_like(t)
    z['clamp']=i
    wr=(z['d_peak']-z['dr_g2'])**2/rs if rs else np.zeros_like(t)
    out=dict(deck_sha256=sha256(x.encode()).hexdigest(),series_ohm=rs,junctions=j,maximum_step_s=step,
        stop_s=end,grid_V=max(z['grid']),minimum_grid_V=min(z['grid']),peak_A=max(i),minimum_A=min(i),
        diode_pair_mJ=1.e3*np.trapezoid(z['grid']*i,t),resistor_peak_W=max(wr),
        resistor_mJ=1.e3*np.trapezoid(wr,t),gain_pot_V=max(max(abs(z[u])) for u in d.PANEL[:2]),
        worst_panel_V=max(max(abs(z[u])) for u in d.PANEL),**opts)
    return t,z,out


def failed(folder,base,n,rs,j,step,rise,short):
    case=list(old.cases.survey())[n]
    assert case.get('new',True) and not case.get('cold',False)
    params={k:v for k,v in case.items() if k not in ('rise','step','end','fault','cold','knobs')}
    deck=guard(folder,d.trim(base,case['knobs'],**params),rs,j)
    a,b=next(line.split()[1:3] for line in deck.splitlines() if line.startswith(case['fault']+' '))
    deck+=f'Vattack fire 0 PWL(0 0 .001 0 {.001+rise} 1)\nBbad {a} {b} I=v({a},{b})*(1e-14+v(fire)/{short})\n.end\n'
    _,_,r=measure(deck,rs,j,step,.092,dict(index=n,rise_s=rise,fault=case['fault'],short_ohm=short))
    return r


def signal(folder,base,gain,frequency,pk,rs,j,samples=160):
    deck=guard(folder,d.trim(base,(gain,.5,.5,.5,.5),early=237.11,pre=267.11),rs,j)
    assert 'Rinput DR_IN 0 88000' in deck
    deck=deck.replace('Rinput DR_IN 0 88000','Rinput DR_IN vin 88000.05')
    deck+=f'Vplay vin 0 sin(0 {pk} {frequency})\n.end\n'
    n=max(8,int(np.ceil(.050*frequency)))
    t,z,r=measure(deck,rs,j,1/(samples*frequency),n/frequency,
            dict(gain=gain,Hz=frequency,pickup_Vpk=pk,steps_per_period=samples,periods=n))
    u=(n-4+np.arange(4096)/1024)/frequency
    for k in ['grid','dr_p2','dr_cf','dirty_out','sample_out','clamp']:
        a=np.interp(u,t,z[k])
        w=np.fft.rfft(a)*2/len(a)
        harmonics=abs(w[4:4*11:4])
        v=harmonics[0]
        thd=100*np.linalg.norm(harmonics[1:])/max(v,1e-20)
        r[k]=dict(max=max(a),min=min(a),fundamental=v,THD10_percent=thd,
            last_delta=max(abs(a[-1024:]-a[-2048:-1024])),dc=float(a.mean()))
    return r


def run(folder):
    seed=f.base(folder)
    trials=[]
    for rs,j in CHOICES:
        hits=[failed(folder,seed,n,rs,j,1.e-5,rise,short)
              for n,(rise,short) in product((438,308,340,210),((1e-7,.001),(1e-8,.001),(1e-6,10)))]
        print('fault',rs,j,max(r['grid_V'] for r in hits),max(r['peak_A'] for r in hits),flush=True)
        trials+=hits
        (folder/'drive-diodes-faults.json').write_text(json.dumps(trials))
    verify=[]
    for rs,j in CHOICES:
        sub=[r for r in trials if (r['series_ohm'],r['junctions'])==(rs,j)]
        for key in ('grid_V','peak_A'):
            r=max(sub,key=lambda s:s[key])
            if any(x['original']==r for x in verify):continue
            x=failed(folder,seed,r['index'],rs,j,1e-6,r['rise_s'],r['short_ohm'])
            verify.append(dict(original=r,fine=x))
    normal=[]
    for gain,hz,peak in product((.25,1),(82,1000,5000),(0.01,.1,.5,1)):
        group=[signal(folder,seed,gain,hz,peak,rs,j) for rs,j in CHOICES]
        print('gain',gain,hz,peak,[round(row['dr_p2']['fundamental'],4) for row in group],
              [round(1000*row['clamp']['max'],5) for row in group],flush=True)
        normal+=group
        (folder/'drive-diodes-signal.json').write_text(json.dumps(normal))
    ref=[]
    for r in normal:
        if r['gain']==1 and r['Hz']==1000 and r['pickup_Vpk'] in (.1,1):
            fine=signal(folder,seed,1,1000,r['pickup_Vpk'],r['series_ohm'],r['junctions'],320)
            ref.append(dict(original=r,fine=fine))
    result=dict(hardware_verified=False,scope='Single-channel input source and loaded control fixture. Fixed supply and generic tube model. 0.01 ohm observation resistor in series with both or all four junctions. Include startup in global extremes. Read settled harmonics on last four periods. Neither a tube survival model nor a complete amplifier.',
                vendor_sha256=sha256((folder/'BAV199').read_bytes()).hexdigest(),
                faults=trials,fault_check=verify,normal=normal,normal_check=ref)
    (f.OUT/'drive-diodes.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
    print(len(trials),len(verify),len(normal),len(ref))

if __name__=='__main__':run(Path(sys.argv[1]))
