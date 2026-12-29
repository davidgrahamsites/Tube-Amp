"""Measure feedback return ratio around the shunt reference, preserving its input load."""
import argparse
from itertools import product
import json
from pathlib import Path

import numpy as np
from check_screen_compensation import compensated
from check_screen_pass_circuit import RESULT, deck, reference_model, sp

AVG_SHA = '668070521e20b6e07f9e500a1f683fee26a935dd2743f3e169e185913b719e55'


def pass_deck(model, raw, load, vt, beta, cap, series, outcap, additions="", capacitance_scale=1., divider_scale=1., output_esr=0., gate_stop=1000, emitter_ohm=0.):
    circuit = compensated(deck(model,raw,load,vt,beta),cap,series,outcap)
    if additions:
        assert circuit.endswith('\n.end')
        circuit=circuit[:-4]+additions+'\n.end'
    for cap_id,nom in [('Cg1 gp src',10.57e-9),('Cg2 gp raw',130e-12),('Cds raw src',470e-12)]:
        circuit='\n'.join(f'{cap_id} {nom*capacitance_scale}' if line.startswith(cap_id+' ')
                          else line for line in circuit.split('\n'))
    if divider_scale != 1.:
        for name,term,ohms in [('Rfb1','out fb1',499000),('Rfb2','fb1 fb2',499000),
                               ('Rfb3','fb2 fb',499000),('Rbottom','fb 0',10049.9)]:
            circuit='\n'.join(f'{name} {term} {ohms*divider_scale}' if line.startswith(name+' ')
                              else line for line in circuit.split('\n'))
    if output_esr:
        circuit=circuit.replace('Cout out 0 ',f'Resr out co {output_esr}\nCout co 0 ')
    circuit=circuit.replace('Rstop gate gp 1k',f'Rstop gate gp {gate_stop}')
    if emitter_ohm:
        circuit=circuit.replace('Qcas col base cath cas',f'Qcas col base emitter cas\nRdeg emitter cath {emitter_ohm}')
    return circuit


def check(model, raw, load, vt, beta, cap, series, outcap, additions="", capacitance_scale=1., divider_scale=1., output_esr=0., points=80, gate_stop=1000, emitter_ohm=0.):
    circuit = pass_deck(model, raw, load, vt, beta, cap, series, outcap, additions,
                        capacitance_scale, divider_scale, output_esr, gate_stop, emitter_ohm)
    old = 'Xref cath fb 0 ATL431LI_TRANS'
    assert circuit.count(old)==1
    # DC feedback remains unity. At AC the lowpass opens its voltage path.
    # Copy the actual reference terminal current to the divider summing node.
    injection = """Ecopy follow 0 fb 0 1
Rbias follow mid 1meg
Cquiet mid 0 1
Ebuffer buffered 0 mid 0 1
Vtest drive buffered DC 0 AC 1
Vsense drive refpin 0
Fload fb 0 Vsense 1
Xref cath refpin 0 TL431LI_AVG"""
    sp.load(circuit.replace(old,injection))
    sp.cmd('op')
    out=float(sp.vector('v(out)')[0]);fb=float(sp.vector('v(fb)')[0])
    assert abs(fb-float(sp.vector('v(drive)')[0])) < 1e-5
    # Direct independent DC fixture comparison also catches an inverted Fload.
    sp.cmd(f'ac dec {points} 1 10meg')
    f=np.real(np.array(sp.vector('frequency')))
    ret=-np.array(sp.vector('v(fb)'))/np.array(sp.vector('v(drive)'))
    gain=20*np.log10(abs(ret))
    phase=np.rad2deg(np.unwrap(np.angle(ret)))
    if phase[0]>90:
        phase-=360
    ix=np.flatnonzero(np.sign(gain[:-1])!=np.sign(gain[1:]))
    crossings=[]
    for i in ix:
        alpha=gain[i]/(gain[i]-gain[i+1])
        crossings.append(dict(unity_Hz=float(f[i]*(f[i+1]/f[i])**alpha),
            phase_margin_deg=float(180+phase[i]+alpha*(phase[i+1]-phase[i]))))
    sp.cmd('destroy all')
    sp.load(circuit.replace(old,'Vrefbias cath cathpin 0\nXref cathpin fb 0 TL431LI_AVG'))
    sp.cmd('op')
    direct=float(sp.vector('v(out)')[0]);cath=float(sp.vector('v(cath)')[0])
    bias=float(sp.vector('i(vrefbias)')[0])
    sp.cmd('destroy all')
    return dict(reference_A=bias,capacitance_scale=capacitance_scale,raw_V=raw,screen_load_A=load,vt_V=vt,beta=beta,comp_F=cap,series_ohm=series,
        out_F=outcap,out_V=out,direct_out_V=direct,dc_difference_V=abs(out-direct),
        ref_voltage_V=fb,cathode_V=cath,emitter_bias_A=(raw-cath)/330000,
        end_gain_dB=float(gain[-1]),low_freq_gain_dB=float(gain[0]),low_freq_phase_deg=float(phase[0]),crossings=crossings,
        max_sensitivity_dB=float(np.max(-20*np.log10(abs(1+ret)))))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('model',type=Path)
    model=reference_model(p.parse_args().model,AVG_SHA)
    rows=[check(model,v,i,vt,b,c,s,outcap) for (v,i,vt,b),(c,s,outcap) in product(
        product((385.,471.4),(.00123,.083),(2.5,4.5),(10,80)),
        [('2.2n',0,'100n'),('2.2n',1000,'100n'),('2.2n',33000,'1u')])]
    assert all(r['dc_difference_V']<.05 for r in rows)
    RESULT.with_name('screen-feedback-loop.json').write_text(json.dumps(dict(
        checkpoint='CB-301',hardware_verified=False,reference='TL431LI',model_sha256=AVG_SHA,
        first_Hz=1,last_Hz=1e7,points_per_decade=80,rows=rows),indent=2)+'\n')
