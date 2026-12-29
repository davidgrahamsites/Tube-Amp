"""Test both input channels through the native pedal normal, PA340 and loaded mixer."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from check_loaded_return_mix import AMP, change, measure_tone, netlist
import check_pedal_loop as loop

BOARD = AMP/'three-board-layout/boards/Renegade_Main.kicad_sch'


def build(job):
    sic,diode,xml,channel,pickup_mv,volume,hz,steps=job[:8]
    d=netlist(sic,diode,6600,0,0,0,'active',hz)
    c=loop.circuit(xml)
    # Substitute the native return amplifier and both native followers as one unit.
    remove=('RK2 ', 'RBUF_IN ','EBUF ','VINPUT ','Rpedal ','Rpull ','Rstop ','Clead ',
            'XLOW ','RLOW1 ','RLOW2 ')
    for prefix in remove:
        row,=[r for r in d.splitlines() if r.startswith(prefix)]
        d=change(d,row,'* superseded by native Main loop')
    d=change(d,f'VSOURCE PICKUP 0 DC 0 AC 0 SIN(0 0 {hz})',
             f'VSOURCE PICKUP 0 DC 0 AC 1 SIN(0 {pickup_mv/1000} {hz})')
    if channel=='dirty':
        d=change(d,'RK1A INPUT_STOP CL_IN .05','RK1A INPUT_STOP DR_IN .05')
        d=change(d,'RK1B DR_G2 0 .05','RK1B CL_G2 0 .05')
    if volume!=1:
        top,bottom,first,wiper=('RV3A','RV3B','CL_TREBLE_W','CL_G2') if channel=='clean' else ('RV8A','RV8B','DR_TREBLE_W','DIRTY_OUT')
        d=change(d,f'{top} {first} {wiper} 1',f'{top} {first} {wiper} {(1-volume)*1e6}')
        d=change(d,f'{bottom} {wiper} 0 1000000.0',f'{bottom} {wiper} 0 {volume*1e6}')
    port={'GND':'0','+15V':'pos15','-15V':'neg15','CLEAN_OUT':'clean_out','DIRTY_OUT':'dirty_out',
          'PEDAL_SEND':'external_send','PEDAL_NORMAL':'jack_normal','PEDAL_RETURN':'jack_tip',
          'FX_LV_GAIN_OUT':'low'}
    names={v:port.get(k,'loop_'+v) for k,v in c['names'].items()}
    rows=[]
    if sum(device.split()[0] == 'R43' for device in c['devices']) != 1:
        raise ValueError('Expected one clean-output bleed in the native loop')
    d=change(d,'R43 CLEAN_OUT 0 10000000.0','* native loop below owns R43')
    for device in c['devices']:
        name,*tokens=device.split()
        rows.append(' '.join([name[0]+'loop_'+name[1:],*(names.get(tok,tok) for tok in tokens)]))
    for i,(throw,common,closed) in enumerate(c['contacts'][channel]):
        pins=[names[c['names'][n]] for n in (throw,common)]
        rows.extend([f'Rk2_{i} {pins[0]} {pins[1]} {".05" if closed else "1T"}',
                     f'Ck2_{i} {pins[0]} {pins[1]} 5p'])
    rows.extend(['Rjack_normal jack_normal jack_tip .05','Rsend_load external_send 0 10k',
                 'Csend_load external_send 0 2n','Creturn jack_tip 0 500p'])
    return change(d+'\n','.end','\n'.join(rows)+'\n.end')


def solve(job):
    channel,mv,volume,hz,steps=job[3:8]
    cycles=job[8] if len(job)>8 else None
    nodes=['pickup','input_stop','cl_p1','cl_p2','dr_p1','dr_p2','dr_p3','dr_cf',
           'clean_out','dirty_out','external_send','jack_tip','low','fx_return','mix_out','speaker']
    r=measure_tone(build(job),nodes,hz,steps,cycles)
    return dict(channel=channel,pickup_mVpk=mv,volume_fraction=volume,hz=hz,steps=steps,**r)


def child(job):
    run=subprocess.run([sys.executable,__file__,'--worker',json.dumps(job)],capture_output=True,text=True,timeout=360)
    if run.returncode:
        raise RuntimeError(run.stderr[-2400:])
    return json.loads(run.stdout.splitlines()[-1])


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--worker':
        print(json.dumps(solve(json.loads(sys.argv[2])),allow_nan=False))
    else:
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('sic')
        parser.add_argument('diode')
        args=parser.parse_args()
        with TemporaryDirectory() as tmp:
            xml=Path(tmp)/'main.xml'
            subprocess.run([loop.CLI,'sch','export','netlist','--format','kicadxml','-o',str(xml),str(BOARD)],check=True)
            options=[(channel,v,1,1000,192) for channel,levels in [('clean',(3,9,18)),('dirty',(.21,.63,1.26))] for v in levels]
            options += [(channel,100,.1,1000,192) for channel in ('clean','dirty')]
            options += [(channel,v,1,1000,384) for channel,v in [('clean',9),('dirty',.63)]]
            options += [('dirty',100,.1,1000,192,160),('dirty',100,.1,1000,384,160)]
            with ThreadPoolExecutor(max_workers=3) as pool:
                rows=list(pool.map(child,[[args.sic,args.diode,str(xml),*spec] for spec in options]))
        result=dict(checkpoint='CB-197',native_root_sha256=hashlib.sha256(BOARD.read_bytes()).hexdigest(),primary_ohm=6600,rows=rows)
        (AMP/'simulation/normal-signal-chain.json').write_text(json.dumps(result,indent=1)+'\n')
