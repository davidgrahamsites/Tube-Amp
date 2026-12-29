"""Couple the PA340 receiver, the Reverb board and the loaded V4/EL34 reference."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import re
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import numpy as np

import spice_runtime as sp

AMP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AMP/'three-board-layout/tools'))
import check_pedal_headroom as pa

WET = AMP/'reverb-600/simulation/dry-rs1000-knob1-muteFalse.cir'
TARGET = AMP/'simulation/output-load-target.json'
OUTPUT = AMP/'simulation/loaded-return-mix.json'


def change(source, old, new):
    if source.splitlines().count(old) != 1:
        raise ValueError('Missing or ambiguous topology line: '+old)
    return source.replace('\n'+old+'\n','\n'+new+'\n')


def netlist(sic, diode, primary, pedal_mv, tank_mv, angle, mute, hz):
    with patch.object(pa.original, 'SPEC', pa.specification(pa.PAIR)):
        net = pa.deck(sic,diode,pa.RESISTANCE,pa.PARTS[3],pa.PARTS[2],'loaded',310,hz,input_caps=pa.PARTS[:2])
    net = change(net,'VPRE B_PRE 0 313','VPRE B_PRE 0 267.11')
    net = change(net,'VEARLY B_EARLY 0 278','R17 B_PRE B_EARLY 10k\nC12 B_EARLY 0 50u')
    for prefix in ('LSLOW ', 'LSHIGH '):
        row, = [line for line in net.splitlines() if line.startswith(prefix)]
        pins, value = row.rsplit(' ',1)
        net = change(net,row,f'{pins} {float(value)*7600/primary:.17g}')
    net = change(net,f'VINPUT input6 0 dc 0 ac 1 SIN(0 1.35 {hz})',
                 f'VINPUT pedal 0 dc 0 ac 1 SIN(0 {pedal_mv/1000} {hz})\nRpedal pedal tip 100\n'
                 'Rpull tip 0 1meg\nRstop tip input6 1k\nClead tip 0 500p')
    if mute == 'disconnected':
        for prefix in ('C601 ', 'R618 '):
            line, = [s for s in net.splitlines() if s.startswith(prefix)]
            net = change(net,line,'* Reverb branch lifted in comparison fixture')
        return net
    # Keep the native dry divider, its coupling capacitor and both mix resistors
    # already in the PA fixture. Insert the active wet circuit between those nodes.
    net = change(net,'VWET OUT_BUF 0 DC 0 AC 0','* active wet return drives OUT_BUF')
    wet = WET.read_text().split('D601 ',1)[1].split('R616 ',1)[0]
    wet = 'D601 '+wet
    wet = change('\n'+wet,'R612 fx mix 100k','* dry resistor already in main fixture')
    for old,new in {'dryin':'SEND_IN','vp':'pos15','vn':'neg15','outbuf':'OUT_BUF','RPT':'Rtrimtop','RPB':'Rtrimbottom'}.items():
        wet = re.sub(r'\b'+old+r'\b',new,wet,flags=re.I)
    wet = change(wet,'VTANK tanksrc 0 DC 0 AC 0',f'VTANK tanksrc 0 DC 0 SIN(0 {tank_mv/1000} {hz} 0 0 {angle})')
    rx = '.05' if mute=='muted' else '1T'
    wet = change(wet,'RMUTE wetmute 0 1000000000000.0',f'RMUTE wetmute 0 {rx}')
    wet += f'Rfinal WET_AC 0 {rx}\nD603 wet_z WET_AC dz27\nD604 wet_z 0 dz27\n'
    wet += '.model dz27 D(Bv=27 Ibv=5m Cjo=20p)\n'
    return change(net+'\n','.end',wet+'.end')


def run_case(job):
    sic, diode, primary, pedal, tank, phase, mute, hz, steps = job
    text = netlist(sic,diode,primary,pedal,tank,phase,mute,hz)
    nodes = ['pedal','preout','fx_return','mix_out','speaker','pi_g1','pi_g2']
    if mute != 'disconnected':
        nodes += ['wet_ac','out_buf','send_in','driver','drivecap','tankin','recout','wetbuf']
    measured=measure_tone(text,nodes,hz,steps)
    return dict(primary_ohm=primary,pedal_mVpk=pedal,tank_mVpk=tank,phase_deg=phase,
                state=mute,hz=hz,steps=steps,**measured)


def measure_tone(text,nodes,hz,steps,cycles=None):
    text = change(text,'.options method=trap maxord=2','.options method=gear maxord=2')
    sp.load(text)
    sp.cmd('op')
    sp.cmd('save '+' '.join('v('+n+')' for n in nodes))
    if cycles is None:
        cycles = 96 if steps>=384 else 48
    end = cycles/hz
    step = 1/(hz*steps)
    sp.cmd(f'tran {step} {end} {end-20/hz} {step}')
    time = np.array(sp.vector('time'))
    if time[-1] < end-1e-9:
        raise ValueError(('truncated',hz,steps,time[-1],sp.logs[-6:]))
    waves = {n:np.array(sp.vector('v('+n+')')) for n in nodes}
    if 'drivecap' in waves:
        waves['coil_A']=(waves['driver']-waves['drivecap'])/220
    theta = np.arange(2560)/256
    harmonics = np.exp(-2j*np.pi*np.arange(1,11)[:,None]*theta)
    def analyze(v, offset):
        y = np.interp(end+(theta-offset)/hz, time, v)
        h = 2*np.mean((y-y.mean())*harmonics,axis=1)
        return dict(fundamental=float(abs(h[0])),phase_deg=float(np.angle(h[0],deg=True)),
                    ac_peak=float(max(abs(y-y.mean()))),thd_pct=float(100*np.linalg.norm(h[1:])/abs(h[0])) if abs(h[0])>1e-9 else None)
    signals = {n:analyze(v,10) for n,v in waves.items()}
    prior = analyze(waves['speaker'],20)
    watts = signals['speaker']['fundamental']**2/16
    return dict(end_s=float(time[-1]),signals=signals,
                fundamental_W=watts,window_delta_W=watts-prior['fundamental']**2/16,
                deck_sha256=hashlib.sha256(text.encode()).hexdigest())


def child(job):
    proc = subprocess.run([sys.executable,__file__,'--worker',json.dumps(job)],capture_output=True,text=True,timeout=160)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-1800:]+proc.stdout[-600:])
    return json.loads(proc.stdout.splitlines()[-1])


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--worker':
        print(json.dumps(run_case(json.loads(sys.argv[2])),allow_nan=False))
    else:
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('sic_model')
        parser.add_argument('diode_model')
        args=parser.parse_args()
        targets=[r for r in json.loads(TARGET.read_text())['rows'] if r['steps_per_cycle']==384]
        jobs=[]
        for r in targets:
            load=r['primary_ohm']
            mv=10*r['loaded_drive']['fx_return']['fundamental_Vpk']
            for state,tank,angle in [('disconnected',0,0),('muted',0,0),('active',0,0),
                                     ('active',10,0),('active',10,180),('muted',10,0)]:
                jobs.append([args.sic_model,args.diode_model,load,mv,tank,angle,state,1000,192])
        with ThreadPoolExecutor(max_workers=3) as pool:
            rows=list(pool.map(child,jobs))
        OUTPUT.write_text(json.dumps(dict(checkpoint='CB-196',rows=rows,physical_verified=False),indent=1)+'\n')
