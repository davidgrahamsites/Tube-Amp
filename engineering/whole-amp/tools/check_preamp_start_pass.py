"""CB-482. Restore the HD-007 gate-tracking pass stage in the CB-481 empty-bank start."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np

import check_parallel_reservoir_start as start
from check_parallel_bank_ct import measure
from check_ht_precharge import sp

SIM=start.SIM
HD=SIM.parents[1]/'component-selection/heater-divider-rating'
sys.path.insert(0,str(HD/'tools'))
from detector_candidate import base_config
import series_protection as hd7

KEYS=('aftercut','pre','early','xpre.d','xpre.g','xpre.mid','xpre.g2','xpre.s','xpre.regin','xpre.gref','xpre.gref2')


def install(deck,source_ohms,thresholds,delay,capacitive_factor,delayed_lane):
    contract=json.loads((HD/'series-contract.json').read_text())
    base=base_config(json.loads((HD/'detector-contract.json').read_text()))
    sensitivity=dict(vto1=thresholds[0],vto2=thresholds[1],source_ohm=source_ohms)
    block=hd7.build(contract,base,0,'nominal',True,'none',sensitivity,False,False)
    # Parent deck owns its actual reservoir, heater divider and two detector loads.
    # The regulator subcircuit retains its own 200/42.2k output programming network.
    keep=[]
    for line in block.splitlines()[1:]:
        if line.startswith(('VIN ','RHEAT ','COUT ','.nodeset')) or line.strip()=='.end':
            continue
        if line.startswith(('CGS ','CGD ','CGS2 ','CGD2 ')):
            prefix,cap=line.rsplit(' ',1)
            line=prefix+' '+str(float(cap[:-1])*capacitive_factor)+'p'
        lane=line.split(' ',1)[0]
        if delay and lane in ('XREF','XREF2') and (delayed_lane=='both' or lane==delayed_lane):
            fields=line.split()
            pin=fields[1];fields[1]=pin+'_K'
            keep.extend([' '.join(fields),f'S{pin} {pin} {pin}_K TRACK 0 REFREADY'])
            continue
        keep.append(line)
    if delay:
        # An imposed delayed enable after cutoff; both shunts disabled, while gate
        # divider, clamps and parasitic capacitors remain active.
        keep.append('.model REFREADY SW(ron=.01 roff=1e13 vt=.5 vh=.05)')
    remove=['R35 ','Bbias1 ','Bbias2 ','Bpass ','Dpass ','Rprogram ']
    lines=deck.splitlines()
    assert all(sum(l.startswith(key) for l in lines)==1 for key in remove)
    stripped=[l for l in lines if not any(l.startswith(key) for key in remove)]
    assert stripped[-1]=='.end'
    top=['Vmeasure aftercut port 0']
    top.append('Xpre port pre track PREPASS' if delay else 'Xpre port pre PREPASS')
    if delay:
        t=start.REQUEST+delay
        top.append(f'Vtrack track 0 PWL(0 0 {t} 0 {t+.000001} 1)')
    top+=['.subckt PREPASS IN OUT'+(' TRACK' if delay else ''),*keep,'.ends PREPASS','.end']
    return '\n'.join(stripped[:-1]+top)+'\n'


def metrics(t,w,initial,source_r):
    post=t>=start.REQUEST
    edge=post&(t<start.REQUEST+.100)
    elapsed=t-start.REQUEST
    diff=w['xpre.regin']-w['pre']
    src=(w['xpre.s']-w['xpre.regin'])/source_r
    drain=(w['aftercut']-w['xpre.d'])/100
    g1=(w['aftercut']-w['xpre.gref'])/149700
    g2=(w['aftercut']-w['xpre.gref2'])/149700
    cuts=w['stage_input_A']
    err=np.max(np.abs(cuts-drain-g1-g2))
    assert err<2e-7 and t[-1]>=start.END-1e-8,err
    rows=dict(complete_s=t[-1],before_cutoff_closure=initial,stage_input_peak_A=float(max(cuts[post])),peak_stage_input_after_request_s=float(elapsed[post][np.argmax(cuts[post])]),
              pass_resistor_peak_A=float(max(src[post])),max_lm317_diff_V=float(max(diff[post])),
              max_abs_gate_source_V=float(max(np.max(np.abs((w['xpre.g']-w['xpre.mid'])[post])),np.max(np.abs((w['xpre.g2']-w['xpre.s'])[post])))),
              max_upper_mos_drain_source_V=float(np.max((w['xpre.d']-w['xpre.mid'])[post])),
              max_lower_mos_drain_source_V=float(np.max((w['xpre.mid']-w['xpre.s'])[post])),
              max_input_KCL_error_A=float(err),max_preamp_V=float(np.max(w['pre'][post])),
              end_preamp_V=float(w['pre'][-1]),end_early_V=float(w['early'][-1]))
    active=t[post]; charging=cuts[post]
    # Linear interpolation on each adaptive time segment for crossings of 100 mA.
    relative=charging-.100
    fractions=(relative[:-1]>0).astype(float)
    changes=(relative[:-1]*relative[1:]<0)
    rise=changes&(relative[:-1]<0);fall=changes&(relative[:-1]>0)
    fractions[rise]=relative[1:][rise]/(relative[1:][rise]-relative[:-1][rise])
    fractions[fall]=relative[:-1][fall]/(relative[:-1][fall]-relative[1:][fall])
    above=np.flatnonzero(post&(diff>40))
    rows['first_lm317_over_40V_after_request_s']=float(elapsed[above[0]]) if len(above) else None
    rows['last_lm317_over_40V_after_request_s']=float(elapsed[above[-1]]) if len(above) else None
    rows['peak_lm317_diff_after_request_s']=float(elapsed[post][np.argmax(diff[post])])
    rows['stage_input_time_above_100mA_s']=float(np.dot(fractions,np.diff(active)))
    rows['stage_input_charge_above_100mA_C']=float(np.trapezoid(np.maximum(charging-.100,0),active))
    rows['stage_input_charge_first_100ms_C']=float(np.trapezoid(cuts[edge],t[edge]))
    for offset in (.0001,.001,.010,.025,.050,.100,.300,.500,1.,2.,3.,5.,7.):
        if offset>t[-1]-start.REQUEST+1e-9:continue
        rows.setdefault('samples',[]).append(dict(after_request_s=offset,preamp_V=float(np.interp(offset,elapsed,w['pre'])),
            pass_A=float(np.interp(offset,elapsed,src)),bias_paths_A=float(np.interp(offset,elapsed,g1+g2)),
            stage_input_A=float(np.interp(offset,elapsed,cuts)),lm317_diff_V=float(np.interp(offset,elapsed,diff))))
    rows['first_at_95pct_programmed_s']=float(elapsed[np.flatnonzero(post&(w['pre']>=.95*267.11))[0]]) if np.any(post&(w['pre']>=.95*267.11)) else None
    return rows


def run(job):
    ref,diode_path,name,mains,series,vt,r,delay,scale,step,*duration=job
    start.END=duration[0] if duration else 8.
    params=ref['params']; source=next(x for x in ref['rows'] if x['mains_V']==mains and x['phase_deg']==0 and x['heater_resistance_fraction']==(1 if mains==132 else .1) and x['paired_corner']==-1)
    cal=json.loads((SIM/'winding-calibration.json').read_text())
    model=start.read_model(diode_path)
    delayed_lane={'upper reference only':'XREF','lower reference only':'XREF2'}.get(name,'both')
    old_route=start.configure;old_op=sp.cmd;old_eligibility=start.eligibility
    observed={}
    def route(deck,**options):
        options.update(series=series,leakage=(not series and mains==132))
        physical=install(old_route(deck,**options),r,vt,delay,scale,delayed_lane)
        observed['deck_sha256']=sha256(physical.encode()).hexdigest()
        return physical
    def cmd(s):
        if s.startswith('save i(va)'):
            s+=' i(vmeasure) '+' '.join('v('+k+')' for k in KEYS)
        return old_op(s)
    def watch(t,raw,pre,params,request,hz):
        tt=np.asarray(sp.vector('time'))
        waves={k:np.array(sp.vector('v('+k+')')) for k in KEYS};waves['stage_input_A']=np.array(sp.vector('i(vmeasure)'))
        before={'preamp_V':float(np.interp(start.REQUEST-.0001,tt,waves['pre'])),'raw_screen_V':float(np.interp(start.REQUEST-.0001,t,raw))}
        observed['pass']=metrics(tt,waves,before,r)
        return old_eligibility(t,raw,pre,params,request,hz)
    with ExitStack() as stack:
        stack.enter_context(patch.object(start,'configure',route));stack.enter_context(patch.object(sp,'cmd',cmd));stack.enter_context(patch.object(start,'eligibility',watch))
        try:
            sense=measure(source,False,step,model,params,cal)
        except (AssertionError,ValueError) as exc:
            msg=next((v for v in reversed(sp.logs) if 'Timestep too small' in v),str(exc)[-400:])
            return dict(name=name,unresolved=msg,**observed)
    sense['series_control']=series
    return dict(name=name,mains_V=mains,original_series_bank=series,threshold_V=vt,source_ohm=r,
                imposed_reference_delay_s=delay,delayed_reference_lane=delayed_lane,mos_capacitance_factor=scale,capture_step_s=step,
                winding=sense,**observed)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('us1m',type=Path);a=p.parse_args()
    ref=json.loads(start.REFERENCE.read_text())
    jobs=[('132 V',132,False,(-2.5,-4.5),646,0,1,25e-6),('132 V refined',132,False,(-2.5,-4.5),646,0,1,12.5e-6),
          ('132 V reversed devices',132,False,(-4.5,-2.5),646,0,1,25e-6),('132 V nominal',132,False,(-3.5,-3.5),680,0,1,25e-6),
          ('132 V series bank',132,True,(-2.5,-4.5),646,0,1,25e-6),('198 V',198,False,(-2.5,-4.5),714,0,1,25e-6),
          ('132 V double gate capacitance',132,False,(-2.5,-4.5),646,0,2,25e-6),
          *[(f'132 V delay {ms} ms',132,False,(-2.5,-4.5),646,ms*.001,1,25e-6) for ms in (1,10,50)],
          ('132 V to regulation',132,False,(-2.5,-4.5),646,0,1,25e-6,14.),('198 V to regulation',198,False,(-2.5,-4.5),714,0,1,25e-6,14.),
          ('upper reference only',132,False,(-2.5,-4.5),646,.001,1,25e-6),('lower reference only',132,False,(-2.5,-4.5),646,.001,1,25e-6)]
    out={}
    with ProcessPoolExecutor(max_workers=3) as pool:
        futures=[pool.submit(run,(ref,a.us1m.resolve(),*j)) for j in jobs]
        for future in as_completed(futures):
            row=future.result();out[row['name']]=row
            if 'unresolved' in row: print(row['name'],row['unresolved'],flush=True);continue
            m=row['pass'];w=row['winding'];print(row['name'],m['max_lm317_diff_V'],m['stage_input_peak_A'],m['end_preamp_V'],min(c['low']['peak_A'] for c in w['monitor_cases']),max(c['high']['peak_A'] for c in w['monitor_cases']),flush=True)
    paths=[Path(__file__),start.REFERENCE,SIM/'parallel-bank-ct.json',SIM/'preamp-detector-regulation.json',HD/'series-contract.json',
           HD/'tools/series_protection.py',HD/'tools/pass_topology.py',HD/'sources/ATL431A_TRANS.LIB',Path(start.__file__),Path(__file__).with_name('check_parallel_bank_ct.py')]
    receipt=dict(checkpoint='CB-482',hardware_verified=False,scope='Cold tubes and empty reservoirs; simulator pass transistors and LM317L-N are surrogates. TI ATL431 model excludes loop behavior. Delay/stray sensitivity conditional. Stage input current is measured downstream of all parallel cutoff branches. All winding trip settings retained.',
                 input_sha256={str(f.relative_to(SIM.parents[2])):sha256(f.read_bytes()).hexdigest() for f in paths},
                 published_ideal_control=json.loads((SIM/'parallel-bank-ct.json').read_text())['rows'][0],
                 runs=[out[j[0]] for j in jobs])
    (SIM/'preamp-start-pass.json').write_text(json.dumps(receipt,indent=1,allow_nan=False)+'\n')

if __name__=='__main__':
    main()
