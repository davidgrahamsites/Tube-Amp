"""Measure the spring recovery's two OPA2134 sections and R616 with each K3 pole stuck."""
import hashlib
import json
from itertools import product
from pathlib import Path

import numpy as np

import spice_runtime as sp
from check_reverb_trip_shunt import SIM

ROOT=SIM.parent
TANK=ROOT/'reverb-600'
MODEL=ROOT.parent/'solid-state-reverb/simulation/models/OPAx134.LIB'
PROBES=('v(outbuf)','v(outac)','v(wetac)','v(suminv)','i(vpa)','i(vpb)','i(vp)','i(vn)')


def test(net, freq, state, rail, ambient, passive_corner, source, slices=180, solver='standard',
         *, resistance_ohm=None):
    # The -1 / +1 cases are paired passive corners. R616 is 5% and C607 is 10%.
    R=100*(1+.05*passive_corner) if resistance_ohm is None else resistance_ohm
    C=1e-6*(1+.1*passive_corner)
    first = 1 if state in ('both_closed','upstream_only') else 1e12
    final = 1 if state in ('both_closed','final_only') else 1e12
    elements=net.replace('RMUTE wetmute 0 1000000000000.0',f'RMUTE wetmute 0 {first:g}')
    elements=elements.replace('X12a 0 sum vp vn suminv OPAx134','X12a 0 sum vp vn pin_a OPAx134\nVpa pin_a suminv 0')
    elements=elements.replace('X12b 0 outfb vp vn outbuf OPAx134','X12b 0 outfb vp vn pin_b OPAx134\nVpb pin_b outbuf 0')
    elements=elements.replace('R616 outbuf outac 100',f'R616 outbuf outac {R}')
    elements=elements.replace('C607 outac wetac 1u',f'C607 outac wetac {C}')
    options={'standard':'maxord=2 itl4=300','relaxed':'maxord=2 itl4=600 reltol=.01 vntol=1e-4 abstol=1e-9 chgtol=1e-13',
             'first_order':'maxord=1 itl4=600 reltol=.01 abstol=1e-8 gmin=1e-9',
             'damped_second_order':'maxord=2 itl4=600 gmin=1e-8 reltol=.02 abstol=1e-8 vntol=1e-4',
             'damped_first_order':'maxord=1 itl4=600 gmin=1e-8 reltol=.015 abstol=1e-8'}[solver]
    deck=f'''Wet return with two actual OPAx134 model instances
.include "{MODEL}"
Vp vp 0 {rail}
Vn vn 0 {-rail}
Vrecovery wetbuf 0 SIN(0 {source} {freq})
{elements}
Rmix mix 0 100k
Rshunt wetac 0 {final:g}
Da za wetac dz
Db za 0 dz
.model dz D(Bv=27 Ibv=5m Cjo=20p)
.options temp={ambient} method=gear {options}
.end'''
    sp.load(deck);sp.cmd('save '+' '.join(PROBES))
    end=6/freq;step=1/(slices*freq)
    sp.cmd(f'tran {step} {end} 0 {step}')
    t=np.asarray(sp.vector('time'))
    if len(t)<2 or t[-1]<end-1e-9:
        sp.cmd('destroy all')
        raise ValueError(f'Truncated wet output at {t[-1] if len(t) else 0}, target {end}')
    full={k:np.asarray(sp.vector(k)) for k in PROBES}
    sp.cmd('destroy all')
    ts=np.linspace(4/freq,6/freq,2*slices+1)
    w={k:np.interp(ts,t,v) for k,v in full.items()}
    mean=lambda v:float(np.trapezoid(v,ts)/(ts[-1]-ts[0]))
    resistor=(w['v(outbuf)']-w['v(outac)'])/R
    vp,vn=w['i(vp)'],w['i(vn)']
    output=w['v(outbuf)']*w['i(vpb)']+w['v(suminv)']*w['i(vpa)']
    chip=mean(rail*(vn-vp)-output)
    return dict(frequency_Hz=freq,state=state,rail_V=rail,device_temperature_trial_C=ambient,
                R616_ohm=R,C607_F=C,drive_Vpk=source,points_per_cycle=slices,solver=solver,
                amp_source_peak_A=float(w['i(vpb)'].max()),amp_sink_peak_A=float(-w['i(vpb)'].min()),
                final_contact_peak_A=float(max(abs(w['v(wetac)']))/final),
                R616_mean_W=mean(R*resistor**2),R616_peak_W=float(max(R*resistor**2)),
                wet_node_peak_V=float(max(abs(w['v(wetac)']))),
                package_dc_input_W=mean(rail*(vn-vp)),package_output_W=mean(output),
                package_power_balance_W=chip)


def wet_elements():
    original=json.loads((TANK/'simulation/results.json').read_text())
    sha=hashlib.sha256(MODEL.read_bytes()).hexdigest();assert sha==original['model_sha256']
    source=(TANK/'simulation/dry-rs1000-knob1-muteFalse.cir').read_text()
    start=source.index('R610 wetbuf wetmute 10k');end=source.index('R24 mix 0')
    wet='\n'.join(s for s in source[start:end].splitlines() if not s.startswith('R612 '))
    for row in ('RMUTE wetmute 0 1000000000000.0','X12a 0 sum vp vn suminv OPAx134',
                'X12b 0 outfb vp vn outbuf OPAx134','R616 outbuf outac 100','C607 outac wetac 1u'):
        assert wet.splitlines().count(row)==1,row
    return wet,sha


def main():
    wet,sha=wet_elements()
    jobs=product((82.4,1000,20000),('play','both_closed','upstream_only','final_only'),
                 (14.25,15.75),(25,70),(-1,1))
    rows,unresolved=[],[]
    for job in jobs:
        for amplitude in (12.,16.):
            try:
                rows.append(test(wet,*job,amplitude))
            except ValueError as exc:
                unresolved.append(dict(frequency_Hz=job[0],state=job[1],rail_V=job[2],temperature_C=job[3],
                                       passive_corner=job[4],drive_Vpk=amplitude,error=str(exc)))
    zeros=[test(wet,1000,'play',rail,temp,1,0.) for rail,temp in product((14.25,15.75),(25,70))]
    record=dict(checkpoint='CB-328',hardware_verified=False,model_sha256=sha,rows=rows,unresolved=unresolved,idle=zeros)
    finish(record,wet)


def retry(wet,row,*,resistance_ohm=None):
    params=(row['frequency_Hz'],row['state'],row['rail_V'],row['temperature_C'],row['passive_corner'],row['drive_Vpk'])
    attempts=[]
    settings = [(180,'relaxed',360,'first_order'),(720,'relaxed',1440,'first_order'),
                (1440,'relaxed',2880,'first_order')]
    if resistance_ohm is not None:
        settings[1:1] = [(360,'first_order',720,'damped_second_order'),
                          (720,'first_order',1440,'damped_first_order')]
    for coarse,first_solver,fine,second_solver in settings:
        attempt=dict(points=[coarse,fine],solvers=[first_solver,second_solver])
        attempts.append(attempt)
        try:
            first=test(wet,*params,coarse,first_solver,resistance_ohm=resistance_ohm)
            second=test(wet,*params,fine,second_solver,resistance_ohm=resistance_ohm)
        except ValueError as exc:
            attempt['incomplete']=str(exc)
            continue
        delta={k:abs(first[k]-second[k]) for k in
               ('package_power_balance_W','R616_mean_W','amp_source_peak_A','amp_sink_peak_A','wet_node_peak_V')}
        attempt['difference']=delta
        if (delta['package_power_balance_W']<=.01 and delta['R616_mean_W']<=.01
                and max(delta['amp_source_peak_A'],delta['amp_sink_peak_A'])<=.002 and delta['wet_node_peak_V']<=.15):
            return first,dict(initial=row,alternate=second,difference=delta,attempts=attempts)
    raise ValueError('Independent numerical settings disagree: '+str(attempts))


def finish(record,wet):
    # Preserve every first-attempt failure. Count a recovery only if alternate
    # integration order, accuracy settings and doubled resolution agree.
    rows=record['rows'];zeros=record['idle'];errors=[];recovery=record.get('recovered',[])
    for row in record['unresolved']:
        try:
            solved,check=retry(wet,row)
            rows.append(solved)
            recovery.append(check)
        except ValueError as exc:
            errors.append(dict(**row,retry_error=str(exc)))
    record.update(unresolved=errors,recovered=recovery)
    zero={(r['rail_V'],r['device_temperature_trial_C']):r for r in zeros}
    for row in rows:
        rail=row['rail_V']; q=zero[rail,row['device_temperature_trial_C']]['package_power_balance_W']
        # Replace the baseline idle with the data-sheet maximum 5 mA per channel.
        row['package_adjusted_W']=max(row['package_power_balance_W'],2*rail*.010+row['package_power_balance_W']-q)
        row['theta71_at_70C_Tj_C']=70+71*row['package_adjusted_W']
    worst=max(rows,key=lambda r:r['package_adjusted_W'])
    same=test(wet,worst['frequency_Hz'],worst['state'],worst['rail_V'],worst['device_temperature_trial_C'],
              -1 if worst['R616_ohm']<100 else 1,worst['drive_Vpk'],360)
    assert abs(same['package_power_balance_W']-worst['package_power_balance_W'])<.01
    hard=[]
    for r,c,freq in product((95.,105.),(.9e-6,1.1e-6),(82.4,1000.,20000.)):
        # A different fault holds the downstream op-amp output at a 16 V peak
        # sine even with the final wet relay closed. No semiconductor current limiting.
        x=1/(2*np.pi*freq*c);i=16/abs(r+1+1j*x)
        hard.append(dict(R616_ohm=r,C607_F=c,frequency_Hz=freq,contact_Apk=i,R616_mean_W=r*i*i/2))
    record.update(refined_worst=same,stiff_downstream_fault=hard,
        scope='Settled forced 12 / 16 V peak wet-buffer drive, native U12A/B feedback, actual TI electrical model. 1 ohm hot contact. Local device temperature trials; package RthetaJA is not an installed socket measurement. No self-heating feedback.')
    (SIM/'wet-output-heat.json').write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
