"""Start the unloaded 372JX high-voltage rectifier with empty reservoirs at different phases."""
import json
import math
from concurrent.futures import ProcessPoolExecutor
from itertools import product

import numpy as np

from check_main_winding_supply import AMP, rectifier_deck, sp
from check_output_shutdown import rolling


def simulate(job, *, end=1.8, bank_factor=1.2, film_factor=1.2, guard_model=None, cut_s=None, restart=None, stages=(), contact_ohm=.05, welded_stage=None, contact_duty=False, sense_underread_A=0., line_scale=1.1, charge_probe=None, supply_change=None, winding_trip_A=None, heater_probe=None, primary_probe=None, sample_step_s=20e-6, preamp_probe=None):
    nominal, phase, resistance, delay, state = job
    hz = 60 if nominal==120 else 50
    peak = nominal*line_scale*math.sqrt(2)
    currents = dict.fromkeys(('plate','screen','pre','pa','bias'),0.)
    copper = 1. if restart is None else 1+.00393*60
    deck = rectifier_deck(currents,nominal,line_scale,copper,25000,'372JX')
    deck = '\n'.join(line for line in deck.splitlines() if not line.startswith(('Iplate ','Iscreen ','Ipre ','Ibank ','Igrid ')))
    # Start with uncharged capacitors, other secondaries unloaded, and no valve
    # or PA drain. Keep the passive divider, bias rectifier and screen choke.
    rows=[]
    for line in deck.splitlines():
        words=line.split()
        if line.startswith('Vline '):
            line=f'Vline line 0 SIN(0 {peak} {hz} 0 0 {phase})'
        elif line.startswith('Rheater '):
            line='Rheater heater 0 1G' if restart is None else f'Rheater heater 0 {6.3/3.1815}'
        elif words and words[0] in ('C29','C30','C26','C25','C13','C12'):
            factor=bank_factor if words[0] in ('C29','C30') else film_factor
            words[-1]=str(float(words[-1][:-1])*factor)+'u'
            line=' '.join(words)
        elif line in ('D4 da main hvrect','D6 db main hvrect'):
            line=line.replace('main','charge')
        rows.append(line)
    net='\n'.join(rows)
    assert net.count(' charge hvrect')==2
    branch=f'Rstartup charge main {resistance}\n'
    restored = 0.
    if restart is not None:
        lost, restored = restart['lost_s'], restart['restore_s']
        ramp = .0001
        net=net.replace('Rprimary line core ', 'Rprimary switched core ')
        assert 'Rprimary switched core ' in net
        branch += (f'Vlive live 0 PWL(0 1 {lost-ramp} 1 {lost} 0 {restored} 0 {restored+ramp} 1)\n'
                   'Sline line switched live 0 line_switch\n.model line_switch SW(Ron=.001 Roff=1G Vt=.5 Vh=.05)\n')
        for rail, ohms in restart['load_ohm'].items():
            branch += f'Rload_{rail} {rail} 0 {ohms}\n'
    if state!='open' or restart is not None:
        at=delay if state=='timed' else 0.
        cmd=(f'PWL(0 0 {at} 0 {at+.0001} 1)' if at else '1')
        if restart is not None:
            cmd = f'PWL(0 1 {lost-ramp} 1 {lost} 0'
            if state=='timed':
                cmd += f' {restored+delay} 0 {restored+delay+ramp} 1'
            cmd += ')'
        branch+=f'Vallow command 0 {cmd}\nSbypass charge main command 0 bypass_model\n'
    branch+=f'.model bypass_model SW(Ron={contact_ohm} Roff=1e10 Vt=.5 Vh=.05)\n'
    # Each stage bypasses part of the starting resistance by adding a parallel path.
    for index,(after,ohms) in enumerate(stages):
        at = restored+after
        enable = f'PWL(0 0 {at} 0 {at+.0001} 1)'
        if index == welded_stage:
            enable = '1'
        branch += (f'Vstage{index} st{index} 0 {enable}\n'
                   f'Sstage{index} charge mid{index} st{index} 0 bypass_model\n'
                   f'Rstage{index} mid{index} main {ohms}\n')
    if guard_model:
        branch += 'Vguard screen guard_anode 0\nDguard guard_anode main DI_US1M\n'+guard_model+'\n'
    if cut_s is not None:
        feed = 'line' if restart is None else 'switched'
        assert net.count(f'Rprimary {feed} core ')==1
        net=net.replace(f'Rprimary {feed} core ','Rprimary after_cut core ')
        branch+=(f'Vcut allow 0 PWL(0 1 {cut_s} 1 {cut_s+.0001} 0)\n'
                 f'Scut {feed} after_cut allow 0 cut_model\n.model cut_model SW(Ron=.001 Roff=1G Vt=.5 Vh=.05)\n')
    if charge_probe is not None:
        for winding in ('Et p_tap 0 core','Eb p_low 0 core'):
            assert net.count(winding)==1
            net=net.replace(winding,winding.replace(' 0 core',' htct core'))
        branch+='Rct htct 0 .1\n'
    net=net.replace('.end',branch+'.end')
    if supply_change is not None:
        net=supply_change(net)
    sp.load(net)
    sp.cmd('save i(va) i(vb) i(vt) v(main) v(charge) v(screen) v(pre) v(bias)'+(' i(vguard)' if guard_model else '')+(' v(htct)' if charge_probe else '')+(' v(heater)' if charge_probe or heater_probe else '')+(' i(vline)' if primary_probe else ''))
    if preamp_probe is not None:
        sp.cmd('save v(early) v(href)')
    step=sample_step_s
    sp.cmd(f'tran {step} {end} 0 {step} uic')
    t=np.asarray(sp.vector('time'))
    assert t.size>1 and t[-1]>=end-1e-8,sp.logs[-6:]
    ts=np.arange(round(end/step)+1)*step
    def read(key):
        return np.interp(ts,t,sp.vector(key))
    windings=[read(k) for k in ('i(va)','i(vb)','i(vt)')]
    if restart is not None:
        start = np.searchsorted(ts,restored-1e-10)
        windings = [i[start:] for i in windings]
    else:
        start = 0
    n=round(1/(hz*step))
    rms=np.maximum.reduce([np.sqrt(np.maximum(0.,rolling(a*a,n))) for a in windings])
    time_rms=ts[start+n-1:]-restored
    rail=read('v(main)')[start:]
    contact=read('v(charge)')[start:]-rail
    sample_time=ts[start:]-restored
    power=contact**2/resistance
    targets=np.flatnonzero(rms>=.45*.95)
    result=dict(nominal_V=nominal,phase_deg=phase,resistor_ohm=resistance,delay_s=delay,state=state,
                max_1cycle_A=float(max(rms)),first_fast_trip_s=float(time_rms[targets[0]]) if len(targets) else None,
                peak_winding_A=max(float(max(abs(i))) for i in windings),resistor_peak_W=float(max(power)),
                resistor_energy_J=float(np.trapezoid(power,sample_time)),contact_abs_peak_V=float(max(abs(contact))),
                main_at_bypass_V=float(np.interp(delay,sample_time,rail)),main_max_V=float(max(rail)),main_final_V=float(rail[-1]),
                screen_max_V=float(max(read('v(screen)')[start:])),preamp_max_V=float(max(read('v(pre)')[start:])))
    if winding_trip_A is not None:
        crossings = np.flatnonzero(rms >= winding_trip_A)
        result['winding_trip_s'] = float(time_rms[crossings[0]]) if crossings.size else None
    if guard_model is not None:
        diff=read('v(screen)')[start:]-rail
        guard=read('i(vguard)')[start:]
        result.update(first_cycle_Arms=float(rms[0]),guard_peak_A=float(max(guard)),guard_peak_reverse_V=float(max(-diff)),
                      guard_forward_energy_J=float(np.trapezoid(np.maximum(0.,diff*guard),sample_time)),
                      guard_i2t_A2s=float(np.trapezoid(guard**2,sample_time)),guard_max_100ms_A=float(max(rolling(guard,round(.1/step)))))
    if stages:
        for index,(after,ohms) in enumerate(stages):
            on = np.ones(len(sample_time),dtype=bool) if index==welded_stage else sample_time>=after+.0001
            stage_power = (contact/(ohms+contact_ohm))**2*ohms
            result[f'stage{index+1}'] = dict(resistance_ohm=ohms,close_s=after,
                    peak_W=float(max(stage_power[on])),energy_J=float(np.trapezoid(stage_power*on,sample_time)),
                    transition_cycle_Arms=float(max(rms[(time_rms>=after)&(time_rms<=after+.05)])))
    if contact_duty:
        late=np.flatnonzero(rms>=.45*1.05+sense_underread_A)
        result['first_late_trip_s']=float(time_rms[late[0]]) if late.size else None
        # Conservative independent maxima from a full line cycle before and after closure.
        # This bounds a resistive load-line comparison, not contact arc energy.
        period = 1/hz
        result['contact_duty'] = []
        for after,ohms in [*stages,(delay,0.)]:
            pre = (sample_time>=after-period)&(sample_time<after)
            post = (sample_time>=after+.0001)&(sample_time<=after+.0001+period)
            before_command = (sample_time>=after-.006-period)&(sample_time<after-.006)
            command_peak = float(max(abs(contact[before_command])))
            v = float(max(abs(contact[pre])))
            a = float(max(abs(contact[post])))/(ohms+contact_ohm)
            result['contact_duty'].append(dict(after_s=after,command_peak_V=command_peak,pre_peak_V=v,post_peak_A=a,load_line_W=v*a))
    if restart is not None:
        result.update(main_at_loss_V=float(np.interp(lost-.0001,ts,read('v(main)'))),
                      main_at_restore_V=float(rail[0]),last_100ms_resistor_W=float(np.mean(power[-round(.1/step):])),
                      last_cycle_Arms=float(rms[-1]))
    if charge_probe is not None:
        result['independent_charge']=charge_probe(sample_time,read('v(htct)')[start:],
            read('v(heater)')[start:],contact,rail,hz)
    if heater_probe is not None:
        result['heater_detection'] = heater_probe(ts,read('v(heater)'))
    if primary_probe is not None:
        result['primary'] = primary_probe(ts,read('i(vline)'),hz)
    if preamp_probe is not None:
        result['preamp'] = preamp_probe(ts,read('v(screen)'),read('v(pre)'),read('v(early)'),read('v(href)'))
    sp.cmd('destroy all')
    return result


if __name__=='__main__':
    jobs=list(product((120,220),(0,45,90),(470.,1000.),(.8,1.2),('timed',)))
    jobs.extend((n,90,1000.,1.2,state) for n in (120,220) for state in ('closed','open'))
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(simulate,jobs))
    (AMP/'simulation/ht-precharge.json').write_text(json.dumps(dict(checkpoint='CB-259',
        model='empty +20% main/filter capacitors; unloaded separate windings; cold copper, high mains, no core saturation',
        rows=rows,hardware_verified=False),indent=1)+'\n')
