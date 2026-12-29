"""Trace return endpoints on the saved boards and measure warm model currents."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import numpy as np

from check_coupled_main_supply import AMP, BOARD, assembly, loop, sp

PORTS={
    'Main':['JM032','JM036','JM901','JM902','JM903','JM037'],
    'PowerControl':['JP005','JP006','JP008','JP009','JP010','JP011','JP012','JC010',
                    'JC007','C29','C30','D3','D4','D5','D6'],
    'Reverb':['JR1','JR2','JR3','JR5','JR6'],
}


def read_boards():
    import pcbnew
    records={}
    for name,refs in PORTS.items():
        path=BOARD.parent/f'Renegade_{name}.kicad_pcb'
        raw=path.read_bytes()
        board=pcbnew.LoadBoard(str(path))
        ports={}
        for footprint in board.GetFootprints():
            ref=footprint.GetReference()
            if ref in refs:
                ports[ref]={pad.GetNumber():pad.GetNetname() for pad in footprint.Pads() if pad.GetNumber()}
        if set(ports)!=set(refs) or path.read_bytes()!=raw:
            raise ValueError(f'Board or endpoint inventory changed: {name}')
        records[name]=dict(sha256=hashlib.sha256(raw).hexdigest(),pads=ports)
    return records


def topology(boards):
    src=AMP/'reverb-600/review/grounding-native.xml'
    nets=ET.parse(src).findall('.//nets/net')
    endpoints={(p.get('ref'),p.get('pin')):net.get('name') for net in nets for p in net.findall('node')}
    groups=[[('D4','1'),('D6','1'),('F2','1')],[('F2','2'),('C29','1'),('S2','1')],
            [('S2','2'),('T2','CT'),('L1','1')],[('T1','CT'),('C30','2')]]
    for group in groups:
        if len({endpoints[key] for key in group})!=1:
            raise ValueError(('600R-1 supply partition changed',group))
    main=boards['Main']['pads']
    reverb=boards['Reverb']['pads']
    pairs=[('JM901','JR1'),('JM036','JR5')]
    for m,r in pairs:
        if main[m]!=reverb[r] or main[m]['2']!='GND':
            raise ValueError(('Interboard signal and return pair changed',m,r))
    return dict(source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
                native_groups=groups,interboard_pairs=pairs)


def supply_sheet_coverage(directory):
    schematic=BOARD.parent/'Renegade_PowerControl.kicad_sch'
    xml=Path(directory)/'power.xml'
    subprocess.run([loop.CLI,'sch','export','netlist','--format','kicadxml','-o',str(xml),str(schematic)],check=True)
    refs={c.get('ref') for c in ET.parse(xml).findall('.//components/comp')}
    expected=['D3','D4','D5','D6','C29','C30','JP005','JP006','JP008','JP011','JP012']
    return dict(root_sha256=hashlib.sha256(schematic.read_bytes()).hexdigest(),
                checked_board_refs=expected,present=[r for r in expected if r in refs],
                absent=[r for r in expected if r not in refs])


def measure(job):
    sic,diode,xml,index,nominal,line,end,steps,drive=job
    net=assembly(sic,diode,xml,index,nominal,line,line!=1,False,drive,'372JX')
    old='C30 mid 0 220u'
    if net.splitlines().count(old)!=1:
        raise ValueError('Reservoir branch changed')
    sp.load(net.replace(old,'C30 mid reservoir_return 220u\nVC30 reservoir_return 0 0'))
    sp.cmd('option itl4=300')
    names=['i(va)','i(vb)','i(vt)','i(vc30)','v(speaker)']
    sp.cmd('save '+' '.join(names))
    dt=.001/steps
    sp.cmd(f'tran {dt} {end} {end-.201} {dt}')
    t=np.asarray(sp.vector('time'))
    if not t.size or t[-1]<end-1e-8:
        raise RuntimeError(('Incomplete transient',sp.logs[-8:]))
    raw={n:sp.vector(n) for n in names}
    def window(start):
        grid=start+np.arange(25600)/256000
        a,b,tap,cap,load=[np.interp(grid,t,raw[n]) for n in names]
        waves=dict(positive_rectifier_bus=a+b,transformer_centre_tap=tap+b,
                   lower_reservoir_negative=cap,remaining_load=a+b-cap)
        metrics={n:dict(mean_A=float(np.mean(v)),rms_A=float(np.sqrt(np.mean(v*v))),
                        peak_A=float(max(abs(v)))) for n,v in waves.items()}
        fundamental=2*abs(np.mean(load*np.exp(-2j*np.pi*1000*(grid-start))))
        metrics['speaker_fundamental_W']=float(fundamental**2/16)
        return metrics
    return dict(mains_V=nominal*line,pickup_mVpk=drive,index=index,end_s=end,steps=steps,
                prior=window(end-.2),final=window(end-.1))


def child(job):
    r=subprocess.run([sys.executable,__file__,'--one',json.dumps(job)],capture_output=True,text=True,check=True,timeout=420)
    return json.loads(r.stdout.splitlines()[-1])


if __name__=='__main__':
    if sys.argv[1:2]==['--one']:
        print(json.dumps(measure(json.loads(sys.argv[2])),allow_nan=False))
    else:
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('sic');parser.add_argument('diode')
        args=parser.parse_args()
        boards=read_boards()
        nets=topology(boards)
        ref=json.loads((AMP/'simulation/winding-rated-output.json').read_text())['trials']
        full=next(ts[-1] for ts in ref if ts[-1]['mains_V']==220)
        conditions=[(1,220,1,2.4,128,full['pickup_mVpk']),(2,220,1.1,.8,384,200)]
        with TemporaryDirectory() as directory:
            coverage=supply_sheet_coverage(directory)
            xml=Path(directory)/'main.xml'
            subprocess.run([loop.CLI,'sch','export','netlist','--format','kicadxml','-o',str(xml),str(BOARD)],check=True)
            with ThreadPoolExecutor(max_workers=2) as pool:
                currents=list(pool.map(child,[[args.sic,args.diode,str(xml),*case] for case in conditions]))
        (AMP/'simulation/return-current-paths.json').write_text(json.dumps(dict(
            checkpoint='CB-205',boards=boards,topology=nets,power_schematic=coverage,currents=currents),indent=1)+'\n')
