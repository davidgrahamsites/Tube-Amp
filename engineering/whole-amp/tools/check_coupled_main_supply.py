"""Co-simulate mains rectification, adjustable bias and all six loaded tubes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from check_normal_signal_chain import AMP, BOARD, build, loop
from check_main_winding_supply import LOADS, rectifier_deck
import spice_runtime as sp

REPLAY=AMP/'simulation/main-winding-supply.json'


def assembly(sic,diode,xml,index,nominal,line,hot,fixed,pickup=None,winding="372FX",trim=None,screen_ohm=4700):
    loads=json.loads(LOADS.read_text())['rows'][index]
    r=next(r for r in json.loads(REPLAY.read_text())['rows'] if
           r['audio_index']==index and r['mains_V']==nominal and r['line_fraction']==line and
           r['max_step_s']==4e-5 and (r['copper_multiplier']>1)==hot)
    source=build([sic,diode,xml,loads['channel'],loads['pickup_mVpk'] if pickup is None else pickup,1,1000,192])
    for label, node in [('R41','EL34_SA'),('R42','EL34_SB')]:
        pattern=rf'(?im)^({label} B_SCREEN {node}) 4700(?:[.]0)?$'
        source, count=re.subn(pattern,rf'\g<1> {screen_ohm:g}',source)
        if count!=1:
            raise ValueError(f'Missing 4.7 kilohm baseline for {label}')
    # Keep every tube, OT, grid return, mixer branch and the native normal/jack network.
    # Replace active return electronics with their linear midband circuit only here.
    front=source.split('* BEGIN MODEL PA340 BERKELEY COMPATIBLE')[0]
    native=source[source.index('Cloop_901 '):].split('.end\n')[0]
    lines=[]
    for row in native.splitlines():
        if row.startswith('Xloop_'):
            name,plus,minus,pos,neg,out,model=row.split()
            if model!='OPAx134':
                raise ValueError(row)
            row=f'E{name} {out} 0 {plus} {minus} 100000'
        lines.append(row)
    audio=front+'\n'+'\n'.join(lines)+'''
Vpos pos15 0 15
Vneg neg15 0 -15
VWET OUT_BUF 0 0
Epa pa_lin 0 low 0 20.7597173
Cblock_pa pa_lin pa_ac 1.1u
Rout_pa pa_ac fx_return 2724
Rbleed_pa fx_return 0 1meg
Rextra_pa fx_return 0 1meg
'''
    if fixed:
        return audio+'.end\n'
    currents={k:v['mean_A'] for k,v in loads['currents'].items()}
    trim=r['trim_ohm'] if trim is None else trim
    supply=rectifier_deck(currents,nominal,line,r['copper_multiplier'],trim,winding).splitlines()[1:]
    for prefix in ('VMAIN ','VSCREEN ','VPRE ','VBIAS ','R17 ','C12 '):
        matches=[row for row in audio.splitlines() if row.startswith(prefix)]
        if len(matches)!=1:
            raise ValueError(prefix)
        audio=audio.replace(matches[0]+'\n','')
    # Series sense sources preserve branch polarity. Capacitors and available supply
    # voltages remain on the supply side for the power-stage probes.
    names={'main':'b_main','screen':'b_screen','pre':'b_pre','early':'b_early','bias':'bias_out'}
    records=[]
    for row in supply:
        if row.startswith(('Iplate ','Iscreen ','Ipre ','Igrid ','.options ','.end')):
            continue
        parts=row.split()
        records.append(' '.join([parts[0],*(names.get(x,x) for x in parts[1:])]))
    s=r['signals']
    guess={n:s[f'v({n})']['mean'] for n in ('main','screen','pre','bias','href')}
    ic={'b_main':guess['main'],'mid':guess['main']/2,'b_screen':guess['screen'],
        'b_pre':guess['pre'],'b_early':guess['pre']-30,'bias_out':guess['bias'],
        'bias_filter':guess['bias']*(1+22000/(33000+trim)),
        'href':guess['href']}
    return audio+'\n'.join(records)+'\n.ic '+' '.join(f'v({n})={v}' for n,v in ic.items())+'\n.end\n'


def solve(job, *, extra_nodes=()):
    sic,diode,xml,index,nominal,line,hot,fixed,end,steps,*drive=job
    d=assembly(sic,diode,xml,index,nominal,line,hot,fixed,*drive[:4])
    screen_ohm=drive[3] if len(drive)>3 else 4700
    sp.load(d)
    if len(drive)>4 and drive[4]:
        sp.cmd('option itl4=300')
    nodes=['speaker','b_main','b_screen','b_pre','b_early','bias_out','k_a','k_b',
           'el34_sa','el34_sb','ot_pa','ot_pb','el34_ga','el34_gb','dr_cf','low','fx_return']
    if not fixed:
        nodes+=['heater','href','mid']
    saved=['v('+n+')' for n in [*nodes,*extra_nodes]]
    if not fixed:
        saved+=['i(va)','i(vb)','i(vt)','i(vline)','i(lch)']
    sp.cmd('save '+' '.join(saved))
    dt=.001/steps
    sp.cmd(f'tran {dt} {end} {end-.201} {dt}')
    t=np.asarray(sp.vector('time'))
    if not t.size or t[-1]<end-1e-8:
        raise ValueError(('truncated',job[3:],t[-1] if t.size else None,sp.logs[-12:]))
    traces={k:np.asarray(sp.vector(k)) for k in saved}
    if not all(np.isfinite(v).all() for v in traces.values()):
        raise ValueError('nonfinite waveform')
    def window(stop):
        phase=np.arange(12800)/128
        times=stop+(phase-100)*.001
        w={k:np.interp(times,t,v) for k,v in traces.items()}
        v=lambda n:w['v('+n+')']
        speaker=v('speaker')
        spectrum=2*np.abs(np.fft.rfft(speaker-speaker.mean()))/len(speaker)
        # Harmonics of the tone exclude ripple and intermodulation sidebands.
        fundamental=spectrum[100]
        s=dict(fundamental_W=fundamental**2/16,load_rms_W=float(np.mean(speaker**2))/8,
               thd_pct=100*np.linalg.norm(spectrum[200:1001:100])/fundamental if fundamental>.01 else None)
        for n in ['b_main','b_screen','b_pre','b_early','bias_out','dr_cf']:
            a=v(n);s[n]=dict(mean=float(a.mean()),pp=float(np.ptp(a)))
        for side,p in [('a','ot_pa'),('b','ot_pb')]:
            k=v('k_'+side);screen=v('el34_s'+side)
            # Use the explicit 6CA7 model equations to separate plate, screen and grid
            # conduction from terminal displacement current.
            plate=v(p);g=v('el34_g'+side)
            at=.636*np.arctan((plate-k)/23)
            gs=np.maximum((screen-k)/9.3+(g-k)*.95,0)**1.5
            ip=.00186*gs*at; isc=.001518*gs*(1.1-at)
            s[side]=dict(plate_mA=1000*float(ip.mean()),screen_mA=1000*float(isc.mean()),
                         plate_W=float(np.mean((plate-k)*ip)),screen_W=float(np.mean((screen-k)*isc)),
                         screen_resistor_W=float(np.mean((v('b_screen')-screen)**2/screen_ohm)),
                         screen_mean_V=float(np.mean(screen-k)),screen_peak_V=float(np.max(screen-k)),
                         plate_peak_V=float(np.max(plate-k)))
        if not fixed:
            rms=lambda a:float(np.sqrt(np.mean(a*a)))
            s.update(heater_Vrms=rms(v('heater')),ht_upper_Arms=rms(w['i(va)']),
                     ht_tap_Arms=rms(w['i(vt)']),ht_lower_Arms=rms(w['i(vb)']),
                     choke_Adc=float(w['i(lch)'].mean()),primary_VA=nominal*line*rms(w['i(vline)']),
                     follower_heater_abs_max_V=float(np.max(abs(v('dr_cf')-v('href'))+abs(v('heater'))/2)),
                     cap_top_max_V=float(max(v('b_main')-v('mid'))),cap_bottom_max_V=float(max(v('mid'))))
        return s
    return dict(audio_index=index,mains_V=nominal,line_fraction=line,hot_copper=hot,fixed=fixed,
                end_s=end,steps=steps,pickup_mVpk=drive[0] if drive else None,prior=window(end-.1),final=window(end))


def child(job):
    proc=subprocess.run([sys.executable,__file__,'--one',json.dumps(job)],capture_output=True,text=True,timeout=360)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-1600:])
    return json.loads(proc.stdout.splitlines()[-1])



def match_power(args, xml, mains):
    baseline = json.loads((AMP/'simulation/coupled-main-supply.json').read_text())['rows']
    initial = next(r for r in baseline if r['audio_index']==1 and r['mains_V']==mains
                   and r['line_fraction']==1 and not r['fixed'] and r['end_s']==1.6)
    x0, p0 = 9., initial['final']['fundamental_W']
    x1 = x0 * (25/p0)**.5
    trials = []
    for _ in range(6):
        job = [args.sic,args.diode,str(xml),1,mains,1,False,False,2.4,128,x1]
        result = child(job)
        trials.append(result)
        p1 = result['final']['fundamental_W']
        if abs(p1-25) <= .015:
            return trials
        slope = (p1-p0)/(x1-x0)
        if slope <= 0:
            raise ValueError(('Output power failed to rise with drive', mains, trials))
        x0,p0,x1 = x1,p1,x1+(25-p1)/slope
    raise ValueError(('Did not bracket 25 W', mains, trials))


if __name__=='__main__':
    if sys.argv[1:2]==['--one']:
        print(json.dumps(solve(json.loads(sys.argv[2])),allow_nan=False))
    else:
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('sic');parser.add_argument('diode')
        parser.add_argument('--match-power',action='store_true')
        args=parser.parse_args()
        with TemporaryDirectory() as tmp:
            xml=Path(tmp)/'main.xml'
            subprocess.run([loop.CLI,'sch','export','netlist','--format','kicadxml','-o',str(xml),str(BOARD)],check=True)
            if args.match_power:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    searches=list(pool.map(lambda mains:match_power(args,xml,mains),(120,220)))
                (AMP/'simulation/supply-matched-power.json').write_text(json.dumps(
                    dict(checkpoint='CB-199',target_fundamental_W=25,trials=searches),indent=1)+'\n')
                sys.exit(0)
            cases=[(i,120,1,False,True,.4,96) for i in (0,1,2,3)]
            cases += [(i,m,1,False,False,1.6,96) for i in range(4) for m in (120,220)]
            cases += [(1,m,line,True,False,1.6,96) for m in (120,220) for line in (.9,1.1)]
            cases += [(1,220,1,False,False,3.2,192)]
            with ThreadPoolExecutor(max_workers=3) as pool:
                rows=list(pool.map(child,[[args.sic,args.diode,str(xml),*case] for case in cases]))
        (AMP/'simulation/coupled-main-supply.json').write_text(json.dumps(dict(checkpoint='CB-199',rows=rows),indent=1)+'\n')
