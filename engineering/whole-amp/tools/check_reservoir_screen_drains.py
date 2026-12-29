"""CB-480. Keep the screen-regulator loads at their physical terminals during turn-off."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import numpy as np

from check_screen_feedback_loop import AVG_SHA, pass_deck, reference_model, sp
from check_screen_start_clamp import read_model

AMP = Path(__file__).resolve().parents[1]
SIM = AMP / 'simulation'
SOURCE = AMP.parents[1] / 'engineering/component-selection/current-build/reservoir-balance-hot.json'
BANK = 510.31
REFERENCE = 1.65
SENSE_R = 12.02e6*(1-.002875)
OPEN = .020
STOP = 240.
PIN_NODES = ('raw','base','cath','out')
MODELS = ('intact','base open','cathode feed open')


def regulator(model, fault):
    deck = pass_deck(model,BANK,0,3.5,30,None,0,100e-9,
                     'Cbase base 0 1u\nClocal cath cc 22n\nRlocal cc fb 2200',
                     divider_scale=.1,output_esr=47,emitter_ohm=100)
    deck = deck.replace('Xref cath fb 0 ATL431LI_TRANS','Vrefi cath ref_in 0\nXref ref_in fb 0 TL431LI_AVG')
    if fault != 'intact':
        target = {'base open':'Rbase1 raw b1 82k', 'cathode feed open':'Remit1 raw e1 110k'}[fault]
        assert deck.count(target)==1
        deck=deck.replace(target,target.rsplit(' ',1)[0]+' 1e14')
    return deck


def characterize(model):
    curves={}
    for fault in MODELS:
        sp.load(regulator(model,fault))
        sp.cmd('save v(raw) v(base) v(cath) v(out) i(vraw) i(vrefi)')
        sp.cmd('dc vraw 511 0 -1')
        keys = ['v('+k+')' for k in PIN_NODES]+['i(vraw)','i(vrefi)']
        wave = {k:np.array(sp.vector(k))[::-1] for k in keys}
        sp.cmd('destroy all')
        v=wave['v(raw)'];assert len(v)==512 and np.array_equal(v,np.arange(512))
        ibase = (v-wave['v(base)'])/(1e14 if fault=='base open' else 246e3)
        icath = (v-wave['v(cath)'])/(1e14 if fault=='cathode feed open' else 330e3)
        wave.update(total_A=-wave['i(vraw)'], strings_A=ibase+icath)
        curves[fault]=wave
    return curves


def rows():
    for (cu,cl,cs), (ru,rl), (iu,il), start in product(product((.8,1.2),repeat=3),
            product((.95,1.05),repeat=2),product((0.,.00088/400),repeat=2),('settled','equal charge')):
        cu,cl,cs=np.array([220,220,50])*1e-6*[cu,cl,cs]
        ru*=220e3;rl*=220e3
        mid=(BANK*(1/ru+iu)+2*REFERENCE/SENSE_R)/(1/ru+iu+1/rl+il+2/SENSE_R)
        if start=='equal charge':mid=BANK*cu/(cu+cl)
        yield dict(cu=cu,cl=cl,cs=cs,ru=ru,rl=rl,iu=iu,il=il,mid=mid,start=start)


def currents(profile,v,curves):
    if profile=='CB478': return v*(1/(246e3*1.05)+1/(330e3*1.05))
    if profile=='two grounded nominal':return v*(1/246e3+1/330e3)
    if profile=='guard only': return np.maximum(0,v-10)/86100.
    w=curves[profile if profile in MODELS else 'intact']
    if profile=='two actual strings only':return np.interp(v,w['v(raw)'],w['strings_A'])
    load=np.interp(v,w['v(raw)'],w['total_A'])
    if profile!='guard open':load+=np.maximum(0,v-(13 if profile=='guard at 13V' else 10))/86100.
    return load


def sweep(profile,cases,curves,dt=.1):
    # State is voltage at the whole bank and at the plate capacitor midpoint.
    def vector(k):return np.array([r[k] for r in cases])
    cu,cl,cs=map(vector,('cu','cl','cs'))
    ru,rl,iu,il=map(vector,('ru','rl','iu','il'))
    gu=(0 if profile=='upper bleeder open' else 1/ru)+iu
    gl=(0 if profile=='lower bleeder open' else 1/rl)+il
    if profile=='both 18k close':
        gu+=1/18e3;gl+=1/18e3
    det=(cu+cs)*(cu+cl)-cu*cu
    def slope(y):
        bank,mid=y
        itop=(bank-mid)*gu
        ib=-currents(profile,bank,curves)-itop-4*(bank-REFERENCE)/SENSE_R
        im=itop-mid*gl-2*(mid-REFERENCE)/SENSE_R
        return np.array([((cu+cl)*ib+cu*im)/det,(cu*ib+(cu+cs)*im)/det])
    y=np.array([np.full(len(cases),BANK),vector('mid')])
    def sections(y):return np.array([y[0]-y[1],y[1]])
    minimum=sections(y);first=np.full_like(minimum,np.inf);at=np.zeros_like(minimum)
    for tick in range(round(STOP/dt)):
        before=sections(y)
        a=slope(y);b=slope(y+dt*a/2);c=slope(y+dt*b/2);d=slope(y+dt*c)
        y=y+dt*(a+2*b+2*c+d)/6
        after=sections(y)
        lower=after<minimum;at[lower]=(tick+1)*dt;minimum=np.minimum(minimum,after)
        ix=(before>0)&(after<=0)&np.isinf(first)
        first[ix]=(tick+before[ix]/(before[ix]-after[ix]))*dt
    summary={}
    for i,section in enumerate(('upper','lower')):
        k=np.argmin(minimum[i]);z=first[i,k]
        summary[section]=dict(min_V=float(minimum[i,k]),at_s=float(at[i,k]),
                              first_zero_s=float(z) if np.isfinite(z) else None,
                              cases_below_minus_1V=int(sum(minimum[i]<-1)),parts=cases[k])
    zeros=(iu==0)&(il==0)
    return dict(cases=len(cases),seconds=STOP,step_s=dt,
                any_section_below_minus_1V=int(np.sum(np.min(minimum,axis=0)<-1)),
                both_cap_leakages_zero_below_minus_1V=int(np.sum(np.min(minimum[:,zeros],axis=0)<-1)),
                zero_leakage_cases=int(sum(zeros)),**summary)


def direct(model,diode,p,profile,method,step):
    # Stiff charging source disconnects, leaving separate main and raw screen
    # nodes, the choke, working component terminals and initial DC operating point.
    deck=regulator(model,'intact')
    extra=f'''Vcharge incoming 0 {BANK}
Vopen command 0 PWL(0 1 {OPEN} 1 {OPEN+.000001} 0)
Scharge incoming bank command 0 contact
.model contact SW(ron=.01 roff=1e13 vt=.5 vh=.1)
Cupper bank mid {p['cu']}
Clower mid 0 {p['cl']}
Rupper bank mid {p['ru']}
Rlower mid 0 {p['rl']}
Rcu bank coil 75
Lch coil raw 8
Cscreen raw 0 {p['cs']}
Dcatch raw bank DI_US1M
{diode}
Vmonitor pickup 0 {REFERENCE}
Rbmain bank pickup {SENSE_R/2}
Rbscreen raw pickup {SENSE_R/2}
Rbmid mid pickup {SENSE_R/2}'''
    if profile=='two reverse diodes':
        extra+='\nVclampsense 0 clamp_an 0\nDlower clamp_an mid DI_US1M\nDupper mid bank DI_US1M'
    if profile=='both 18k close':
        extra+='\nBopposite disc 0 V=1-V(command)\nSdu bank du disc 0 contact\nRdu du mid 18k\nSdl mid dl disc 0 contact\nRdl dl 0 18k'
    if profile!='guard open':extra+='\nBguard raw 0 I=max(0,V(raw)-10)/86100'
    for supply,ends in [('iu','bank mid'),('il','mid 0')]:
        if p[supply]:extra+=f'\nR{supply} {ends} {1/p[supply]}'
    assert p['start']=='settled' and deck.count('Vraw raw 0 '+str(BANK))==1
    deck=deck.replace('Vraw raw 0 '+str(BANK),extra).replace('.options reltol=',f'.options method={method} reltol=')
    sp.load(deck)
    keys=('bank','mid','raw','out','base','cath');probe=' '.join('v('+k+')' for k in keys)
    sp.cmd('save '+probe+' i(lch) i(vrefi)'+(' i(vclampsense)' if profile=='two reverse diodes' else ''))
    sp.cmd(f'tran {step} 100 0 {step}')
    t=np.array(sp.vector('time'))-OPEN
    assert t[-1]>99.97,(t[-1],sp.logs[-8:])
    w={k:np.array(sp.vector('v('+k+')')) for k in keys}
    w.update(upper=w['bank']-w['mid'],lower=w['mid'],choke_A=np.array(sp.vector('i(lch)')),
             reference_A=np.array(sp.vector('i(vrefi)')))
    if profile=='two reverse diodes':w['lower_diode_A']=np.array(sp.vector('i(vclampsense)'))
    sp.cmd('destroy all')
    out={'method':method,'step_s':step,'last_s':float(t[-1]),'netlist_sha256':sha256(deck.encode()).hexdigest()}
    for k in ('upper','lower'):
        idx=np.flatnonzero((t>=0)&(w[k]<0))
        z=None if not idx.size else float(np.interp(0,w[k][idx[0]-1:idx[0]+1][::-1],t[idx[0]-1:idx[0]+1][::-1]))
        out[k]=dict(first_zero_s=z,minimum_V=float(min(w[k])))
        if z is not None:out[k]['at_first_zero']={m:float(np.interp(z,t,v)) for m,v in w.items()}
    if 'lower_diode_A' in w:out['lower_diode_peak_A']=float(np.max(w['lower_diode_A']))
    out['initial']={m:float(np.interp(0,t,v)) for m,v in w.items()}
    sample=np.arange(0,46,.25)
    out['trace']={'time_s':sample.tolist(),**{m:np.interp(sample,t,w[m]).tolist() for m in ('bank','raw','upper','lower')}}
    return out


def main(args):
    model=reference_model(args.ti,AVG_SHA);diode=read_model(args.diode)
    old_rows=json.loads((SIM/'screen-emitter-damping.json').read_text())['rows']
    old=next(r for r in old_rows if r['raw_V']==385 and r['screen_load_A']==.00123
             and r['emitter_ohm']==100 and r['vt_V']==3.5 and r['beta']==30)
    c=regulator(model,'intact').replace('Iload out 0 0','Iload out 0 .00123').replace('Vraw raw 0 510.31','Vraw raw 0 385')
    sp.load(c);sp.cmd('op')
    dc_control = {k:float(sp.vector(x)[0])-old[k] for k,x in
                  [('direct_out_V','v(out)'),('reference_A','i(vrefi)'),('cathode_V','v(cath)')]}
    sp.cmd('destroy all')
    assert abs(dc_control['direct_out_V'])<1e-4 and abs(dc_control['reference_A'])<1e-8 and abs(dc_control['cathode_V'])<1e-4,dc_control
    curves=characterize(model);cases=list(rows())
    profiles=('CB478','two grounded nominal','two actual strings only','guard only','guard open','intact','guard at 13V','base open','cathode feed open',
              'upper bleeder open','lower bleeder open','both 18k close')
    groups={k:sweep(k,cases,curves) for k in profiles}
    old=json.loads(SOURCE.read_text())['shutdown_summary']['both intact']
    for sec in ('upper','lower'):
        assert abs(groups['CB478'][sec]['min_V']-old[sec]['min_V'])<.002
        assert abs(groups['CB478'][sec]['first_zero_s']-old[sec]['first_zero_s'])<.001
    direct_runs={}
    for name,sec,guard in [('lower full','lower','intact'),('upper full','upper','intact'),('lower guard open','lower','guard open'),('lower both 18k','lower','both 18k close'),('lower reverse diodes','lower','two reverse diodes')]:
        part=groups['intact' if guard=='two reverse diodes' else guard][sec]['parts'];assert part['start']=='settled'
        pair=[direct(model,diode,part,guard,m,s) for m,s in [('gear',.01),('gear',.005)]]
        assert abs(pair[0][sec]['first_zero_s']-pair[1][sec]['first_zero_s'])<.002
        direct_runs[name]=pair
    dc_points={key:[{'raw_V':int(v),'base_V':float(w['v(base)'][v]),'cathode_V':float(w['v(cath)'][v]),
                     'out_V':float(w['v(out)'][v]),'total_regulator_A':float(w['total_A'][v]),
                     'base_plus_cath_strings_A':float(w['strings_A'][v]),'reference_A':float(w['i(vrefi)'][v])}
                    for v in (0,2,5,10,20,60,100,160,180,260,375,385,470,510)]
               for key,w in curves.items()}
    inputs=[Path(__file__),SOURCE,*(Path(__file__).with_name(n+'.py') for n in
            ('check_screen_feedback_loop','check_screen_pass_circuit','check_screen_compensation','check_loaded_screen_supply',
             'check_residual_decay','check_screen_start_clamp','check_screen_dump_energy')),SIM/'screen-emitter-damping.json']
    evidence=dict(checkpoint='CB-480',hardware_verified=False,scope='Precharged isolated reservoir, valves drawing no current. Real CB304 bias resistor terminals, TI reference average model and CB305 guard current approximation. Generic pass and cascode models. No charge/restart, construction or polarized reverse-run approval.',
                  models={'TI_average_sha256':AVG_SHA,'Diodes_Inc_US1M_sha256':sha256(args.diode.read_bytes()).hexdigest()},
                  source_sha256={str(p.relative_to(AMP.parents[1])):sha256(p.read_bytes()).hexdigest() for p in inputs},
                  cb304_matched_385V_control_difference=dc_control,case_groups=groups,direct=direct_runs,regulator_dc=dc_points)
    (SIM/'reservoir-screen-drains.json').write_text(json.dumps(evidence,indent=1,allow_nan=False)+'\n')
    for k,g in groups.items():print(k,g['any_section_below_minus_1V'],round(g['lower']['min_V'],2),g['lower']['first_zero_s'])
    for k,v in direct_runs.items():print(k,[(r['lower']['first_zero_s'],r['upper']['first_zero_s']) for r in v])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ti',type=Path);parser.add_argument('diode',type=Path)
    main(parser.parse_args())
