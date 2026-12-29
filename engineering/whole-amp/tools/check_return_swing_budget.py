"""Measure channel demand upstream of the PA and check the partition against loaded controls."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from check_loaded_return_mix import measure_tone, sp
from check_normal_signal_chain import AMP, BOARD, build, change, loop


def channel_section(net):
    # V4 and the wet circuit take power from the ideal B_PRE source, so they have
    # no return path into V1–V3 through B_PRE in this fixed-rail comparison.
    lines = net.splitlines()
    first, last = lines.index('R17 B_PRE B_EARLY 10k'), lines.index('R24 MIX_OUT 0 10000000.0')
    active = [line for line in lines[first:last] if not line.startswith(('VMAIN ', 'VSCREEN ', 'VBIAS '))]
    drivers = lines[lines.index('Cloop_901 pos15 0 100n'):]
    sources = [line for line in lines if line.startswith(('.include ', 'RK1A ', 'RK1B ', 'VLV ', 'VNEG '))]
    if len(sources) != 6 or sum(line.startswith('Rloop_43 ') for line in drivers) != 1:
        raise ValueError('Preamp or loop extraction changed')
    # The two 24k input series resistors limit the load on U901. Use 48k to
    # ground for the heaviest resistive load and repeat selected cases open.
    return '\n'.join(['Renegade native preamps and loop', *sources, *active,
                      '.options method=gear maxord=2 reltol=.001 abstol=1n vntol=10u gmin=1e-10 rshunt=1e12 cshunt=1e-14', 'Rboundary low 0 48k', *drivers])


def solve(job):
    sic, diode, xml, mode, channel, mv, volume, hz, steps, cycles = job
    net = build([sic, diode, xml, channel, mv, volume, hz, steps])
    if mode != 'coupled':
        net = channel_section(net)
        if mode == 'open':
            net = change(net, 'Rboundary low 0 48k', 'Rboundary low 0 1T')
        if mode == 'old_bleed':
            net = net.replace('\n.end', '\nRduplicate clean_out 0 10meg\n.end')
    raw = channel + '_out'
    nodes = [raw, 'jack_tip', 'low']
    if mode == 'coupled':
        nodes += ['preout', 'fx_return', 'speaker']
        measure_tone(net, nodes, hz, steps, cycles)
    else:
        sp.load(net)
        sp.cmd('op')
        sp.cmd('save '+' '.join(f'v({n})' for n in nodes))
        dt, end = 1/(hz*steps), cycles/hz
        sp.cmd(f'tran {dt} {end} {end-20/hz} {dt}')
    end = cycles/hz
    time = np.asarray(sp.vector('time'))
    if not len(time) or time[-1] < end-1e-9 or time[0] > end-20/hz+2/(hz*steps):
        raise ValueError(f'Incomplete analysis windows: {sp.logs[-3:]}')
    values = {}
    for name in nodes:
        wave = np.asarray(sp.vector(f'v({name})'))
        windows = []
        for offset in (20,10):
            t = end+(np.arange(5120)/512-offset)/hz
            y = np.interp(t,time,wave)
            windows.append((y.min(),y.mean(),y.max()))
        old,new = np.asarray(windows)
        values[name] = dict(min_V=new[0], mean_V=new[1], max_V=new[2],
                            peak_from_mean_V=max(new[1]-new[0],new[2]-new[1]),
                            prior_extrema_delta_V=max(abs(new-old)))
    return dict(mode=mode, channel=channel, guitar_mVpk=mv, volume=volume, hz=hz,
                steps=steps,cycles=cycles,nodes=values,deck_sha256=sha256(net.encode()).hexdigest())


def child(job):
    proc = subprocess.run([sys.executable,__file__,'--worker',json.dumps(job)],
                          capture_output=True,text=True,timeout=1800)
    if proc.returncode:
        return dict(mode=job[3],channel=job[4],guitar_mVpk=job[5],volume=job[6],hz=job[7],
                    steps=job[8],cycles=job[9],unresolved=proc.stderr[-450:])
    return json.loads(proc.stdout.splitlines()[-1])


if __name__ == '__main__':
    if sys.argv[1:2] == ['--worker']:
        print(json.dumps(solve(json.loads(sys.argv[2])),allow_nan=False))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('sic')
        parser.add_argument('diode')
        args = parser.parse_args()
        with TemporaryDirectory() as directory:
            xml = Path(directory)/'main.xml'
            subprocess.run([loop.CLI,'sch','export','netlist','--format','kicadxml',
                            '-o',str(xml),str(BOARD)],check=True)
            cases = [('coupled','clean',9,1,1000,192,48),('coupled','dirty',.63,1,1000,192,48),
                     ('coupled','clean',100,1,1000,96,48)]
            for channel,mv in (('clean',9),('dirty',.63),('clean',100),('dirty',100)):
                cases.append(('loaded',channel,mv,1,1000,192,160))
            for channel,mv,hz in product(('clean','dirty'),(100,1000),(82.4,1000,5000)):
                if hz==1000 and mv==100:
                    continue
                cycles = max(64,round(hz*.16))
                cases.append(('loaded',channel,mv,1,hz,96,cycles))
            cases += [(mode,'clean',mv,1,1000,192,160) for mode,mv in
                      (('old_bleed',9),('old_bleed',100),('open',100),('open',1000))]
            cases += [('loaded',channel,1000,1,1000,192,320) for channel in ('clean','dirty')]
            jobs = [[args.sic,args.diode,str(xml),*case] for case in cases]
            with ThreadPoolExecutor(max_workers=4) as pool:
                rows = list(pool.map(child,jobs))
        receipt = dict(checkpoint='CB-213',main_root_sha256=sha256(BOARD.read_bytes()).hexdigest(),
                       coupled='CB-197 fixed rails, 6.6 kohm primary and 8 ohm load; one native R43',
                       boundary='48 kohm at U901 output; open-load controls',hardware_verified=False,rows=rows)
        (AMP/'simulation/return-swing-budget.json').write_text(json.dumps(receipt,indent=1)+'\n')
