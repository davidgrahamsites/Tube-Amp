"""Apply the interrupted wet signal to R616, U12 and the final K3 contact on the B1 assembly."""
from pathlib import Path
import sys
from math import isclose
from coupled import solve,Problem,TRIALS,DESIGNS,store,inputs,sources,hashes,sha_bytes,E,read,full,flow_vectors
from positions import sha
import contacts

HERE=Path(__file__).parent
INFO=E/'loss-wet-mute.json'


def override(s,z):
    assert not s.heavy and s.index==272 and s.lands['K3']['A']==0.
    defaults={}
    def drop(k):
        defaults[k]=s.lands.pop(k)
    note=f"K3 output shunt closed and first shunt open. Fixed {z['point']['excitation']:g} V peak at WET_BUF. Separate stress fixture."
    for k,obj in z['R'].items():
        if k!='R616':assert isclose(s.r(k),obj['ohm'])
        else:assert s.r(k)==560. and s.parts[k]['mpn']=='FMP200JR-52-560R'
        drop(k)
        s.amp(k,obj['A'],note,'wave',obj['ohm'])
        assert isclose(s.lands[k]['W'],obj['W'],rel_tol=1.e-6)
    drop('C607')
    s.amp('C607',z['R']['R616']['A'],'Use R616 current with a trial 0.5 Ω series resistance.',r=.5)
    drop('K3')
    s.put('K3',z['contact_W'],'wave','Coil off. Include the output contact. Keep the coil current in the path field.',0.,
            final_contact_A=z['contact_A'],contact_ohm=z['point']['contact'])
    drop('U12')
    s.put('U12',z['U12_W'],'trial',note+' Subtract terminal output power. Raise the idle allocation to 5 mA per amplifier if needed.',
          z['feeding_A'],rail_V=z['point']['rail'],uncorrected_W=z['package_W'],static_extra_W=z['static_adjust_W'])
    for k in list(s.lands):
        if k.startswith('J'):drop(k)
    contacts.add(s)
    s.finished()
    assert len(s.lands)==430 and all(k in defaults for k in ('R616','U12','JR6','K3'))
    return {k:v['W'] for k,v in defaults.items() if s.lands[k]['W']!=v['W']}


def run(folder,opt,h):
    evidence=read(INFO)
    assert not evidence['hardware_verified'] and not evidence['release']
    for k in ('wet_stress','wet_jobs'):assert evidence['inputs'][k+'.py']==sha(HERE/(k+'.py'))
    assert evidence['inputs']['b1-positions.csv']==sha(E/'b1-positions.csv')
    p=Problem(folder,h,TRIALS[opt])
    more=[E/f'wet-levels-{hz:g}.json' for hz in (82.4,1000.,20000.)]
    data=[read(path) for path in more]
    for extra in data:
        assert not extra['release'] and not extra['hardware_verified']
        for path in (HERE/'wet_levels.py',HERE/'wet_jobs.py',INFO):
            assert extra['inputs'][path.name]==sha(path)
        assert extra['maximum']['U12'] in extra['values']
        assert extra['maximum']['R616'] in extra['values']
    options=[v for a in data for v in a['values']]
    peak=max(options,key=lambda r:r['U12_W'])
    assert peak['U12_W']>evidence['selected']['junction']['U12_W']
    high=max(options,key=lambda r:r['R']['R616']['W'])
    assert high['R']['R616']['W']>=evidence['selected']['resistor']['R']['R616']['W']
    tests={**evidence['selected'],'levels':peak,'levels_r':high}
    for kind,x in tests.items():
        s,_,source=inputs(folder,'272')
        files=sources()+[Path(__file__),HERE/'coupled.py',HERE/'axial.py',INFO,HERE/'wet_stress.py',HERE/'wet_jobs.py',*source]
        if kind.startswith('levels'):files.extend([HERE/'wet_levels.py',*more])
        saved=hashes(files)
        replaced=override(s,x)
        v,t=solve(p,s,DESIGNS['leads'])
        v['heat_flow']=flow_vectors.result(p,t)
        state=full(s)
        state.update(interrupted=kind,condition=x['point'],retired_W=replaced)
        v.update(hashes=saved,bridge_input=sha_bytes(s.bridge),hardware_verified=False,release=False,
            input=state,external=s.off,stress=f"Apply {x['point']['excitation']:g} V peak at {x['point']['hz']:g} Hz in the mute trial. Hold 220 V rated Clean and the light auxiliary allocation. Replace the recovery output block. No feedback to supply, OTA, tank or dry path. Use the R616 and U12 results as stress estimates only.")
        assert hashes(files)==saved
        print('wet_board.py',opt,h,kind,v['devices']['R616']['body_C'],v['land_C']['U12'],v['land_C']['U630'],flush=True)
        store(f'{opt}_mute_{kind}-{h:g}-272',v,p.contours(t))


if __name__=='__main__':
    for key in sys.argv[2:]:
        opt,h=key.split(':')
        run(Path(sys.argv[1]),opt,float(h))
