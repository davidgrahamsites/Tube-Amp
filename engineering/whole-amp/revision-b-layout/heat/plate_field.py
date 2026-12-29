"""Compare a real split plate load to the cathode-only patch, including its high impedance node."""
from pathlib import Path
from unittest.mock import patch
from itertools import product
import sys
import numpy as np
from shapely import box
import plate_stack as both
import split_field as cf
from split_field import field,triode,actual,geometry,twin,read,sha,E,dump

NODES=('DR_P3','DR_CF','DR_HALF','DR_FEED')
REGION=box(196,34,278,108)


def delta(board,candidate,core):
    data={}
    for net in NODES:
        with patch.object(cf,'DR',net),patch.object(cf,'REGION',REGION):
            data[net]=cf.overlap(board,candidate,core)
    return data


def pairs(group,plate,cathode):
    result=[]
    for line in group:
        name=line.split()[0]
        if name not in ('R21','R22'):
            result.append(line)
            continue
        a,b,v=line.split()[1:]
        assert float(v)==100000
        r=plate if name=='R21' else cathode
        result.extend([f'{name}{suffix} {a} {b} {r}'for suffix in ('A','B')])
    return result


def solve(group,plate,cathode,cp,cc,ch,ct):
    circuit=pairs(group,plate,cathode)
    if cp:circuit.append(f'Cplate DR_P3 0 {cp:.14g}p')
    if ch:circuit.append(f'Chalf midT 0 {ch:.14g}p')
    if ct:circuit.append(f'Cfeed DR_FEED 0 {ct:.14g}p')
    return triode.solve(circuit,cc)


def effect(v,w,f):
    assert np.min(abs(v))>0 and len(f)==121
    ratio=w/v
    db=20*np.log10(abs(ratio))
    phase=np.angle(ratio,deg=True)
    return dict(gain20k_dB=float(db[-1]),phase20k_deg=float(phase[-1]),
       max_dB=float(np.max(abs(db))),max_phase_deg=float(np.max(abs(phase))),
       max_dB_Hz=float(f[np.argmax(abs(db))]),one_kHz_dB=float(np.interp(1000.,f,db)))


def response(group,caps):
    dc,fr,_,v=triode.solve(group)
    tests=[]
    for plate,cathode in product((190000,200000,210000),repeat=2):
        point,x,_,w=solve(group,plate,cathode,0.,0.,0.,0.)
        assert np.array_equal(x,fr)
        base=effect(v,w,fr)
        if plate==cathode==200000:
            assert base['max_dB']<1.e-7 and abs(dc-point)<1.e-6
        for key,added in caps.items():
            if key.startswith('fringe') and not plate==cathode==200000:continue
            after,z,_,q=solve(group,plate,cathode,*added)
            assert abs(point-after)<1.e-5 and np.array_equal(z,fr)
            tests.append(dict(plate_each=plate,cathode_each=cathode,case=key,dc_V=point,
             resistors_only=base,capacitors_only=effect(w,q,fr),combined=effect(v,q,fr)))
    return dict(dc_V=dc,frequencies_Hz=fr.tolist(),trials=tests)


def run(folder,work):
    path,ref=both.verify(folder)
    pair,first=twin.verify(folder)
    move,last=both.verify(folder,'film')
    board=actual('main')
    core=geometry('main',board)[0]
    all_data={}
    totals={}
    for name,file in [('split',pair),('both',path),('film',move)]:
        d=delta(board,twin.load_board(file),core)
        all_data[name]=d
        totals[name]=[max(case['added_only_pF']for case in d[k])for k in NODES]
        print('plate_field.py',name,totals[name],[q[-1]['delta_pF']for q in d.values()],flush=True)
    totals['five_times']=[5*v for v in totals['film']]
    for extra in (.25,.5,1.,2.,5.,10.):
        totals[f'fringe_{extra:g}pF']=[totals['film'][0]+extra,*totals['film'][1:]]
    deck,q=triode.make(work,220,64,'drive')
    raw=E/'loss-waves-220-128.json'
    base=read(raw)['windows'][-1]
    rail=base['nodes']['b_pre']['mean']
    results={}
    for load in (False,True):
        group,inc=triode.section(deck,rail,load)
        assert any(x.startswith('Cdbb midT DR_FEED ')for x in group)
        v=response(group,totals)
        tag='shunt' if load else 'open'
        print('plate_field.py',tag,max(r['capacitors_only']['max_dB']for r in v['trials']if r['case']=='both'),
              max(r['resistors_only']['max_dB'] for r in v['trials']),flush=True)
        results[tag]=v
    files=[Path(x.__file__)for x in (both,twin,field,triode,cf)]+[Path(__file__),raw,inc,Path(triode.__file__).with_name('profiles.py')]
    dump(E/'plate-field.json',dict(model={p.name:sha(p)for p in files},base=ref['source'],
         split=first['pcb'],both=ref['pcb'],film=last['pcb'],region_mm=list(REGION.bounds),overlap=all_data,tests=results,
         fixture=q['fixture'],rail_V=rail,order=NODES,capacitance_pF=totals,hardware_verified=False,release=False,
         note='Replace positive incremental foil overlap by shunts to ground. Use the same two resistance equivalents for either geometry. The 190, 200 and 210 kΩ per branch sweep tests equivalent R21 and R22 from 95 to 105 kΩ. Subtract each new resistance baseline to isolate capacitor loading. Add independent DR_P3 fringe capacitance as a sensitivity. No 3D field extraction, body capacitance, distortion or full-amplifier measurement.'))


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
