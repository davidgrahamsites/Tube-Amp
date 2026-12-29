"""Restore the fixed 27 C amplifier at both wet ports. Cache only linear responses."""
from pathlib import Path
import sys
import json
import numpy as np
from wet_tone import seed, E, read, sha
from wet_spectrum import FREQ

F=seed.fixture
REF=E.parent.parent/'revision-b/evidence/wet-verified.json'
STATES=tuple(F.STATES)
ARCHES=('arm64','x86_64')


def inputs():
    data=read(REF)
    deps=[Path(m.__file__)for m in (F,F.rm,F.cal,F.C)]
    assert data['inputs']=={p.name:sha(p)for p in deps}
    assert data['frequency_steps']==len(FREQ)==1000 and np.array_equal(FREQ,F.cal.FREQ)
    assert not data['hardware_verified'] and data['states']=={k:list(v) for k,v in F.STATES.items()}
    assert F.K==49 and F.C.DUMMY_OHM==110000. and F.NAMES[F.S]=='speaker'
    return data,{p.name:sha(p) for p in [*deps,REF,Path(__file__)]}


def load(folder,fresh=False):
    data,hashes=inputs()
    F.C.FREQ=F.cal.FREQ
    path=folder/'wet-host.npz'
    if fresh or not path.exists():
        net,r,v=F.rm.make(F.rm.original(folder.parent))
        assert abs(r-data['nominal_leg_ohm'])<1.e-6
        assert abs(v-data['calibration_Vrms'])<1.e-6
        arrays={}
        for state in STATES:
            h,signature=F.host(net,state)
            assert signature==data['fixtures'][state]
            for (mode,source),z in h.items():
                arrays['|'.join((state,mode,source))]=z
            print('wet_host.py',state,'matched',len(h),'responses',flush=True)
        assert inputs()[1]==hashes and len(arrays)==18
        tmp=path.with_suffix('.part.npz')
        np.savez_compressed(tmp,**arrays,stamp=json.dumps(hashes))
        tmp.replace(path)
    groups={state:{} for state in STATES}
    with np.load(path,allow_pickle=False)as files:
        assert json.loads(str(files['stamp']))==hashes
        for key in files.files:
            if key=='stamp':continue
            state,mode,source=key.split('|')
            a=files[key]
            assert np.isfinite(a).all() and a.shape==(1000,len(F.NAMES)+int(mode=='cut'))
            groups[state][mode,source]=a
    for state,h in groups.items():
        expected={('cut',s) for s in ('tank','pedal','injection','output_voltage')}
        if state=='open':expected.update([('stock','tank'),('stock','pedal')])
        assert set(h)==expected
    return data,groups,dict(inputs=hashes,cache_hash=sha(path))


def verify_join(h,m,signal):
    # Independent assembly. Solve for the returned port current and output voltage.
    # The existing connector solves for the opposite pair of variables.
    response=h['cut',signal]
    x=h['cut','injection']
    y=h['cut','output_voltage']
    j=F.NAMES.index('recout')
    p=np.stack((x[:,[j,-1]],y[:,[j,-1]]),axis=2)
    p[:,1,1]+=1/F.C.DUMMY_OHM
    matrix=np.eye(2)-m@p
    forcing=(m@response[:,[j,-1],None])[...,0]
    denom=matrix[:,0,0]*matrix[:,1,1]-matrix[:,0,1]*matrix[:,1,0]
    assert min(abs(denom))>1.e-4
    a=(forcing[:,0]*matrix[:,1,1]-forcing[:,1]*matrix[:,0,1])/denom
    b=(forcing[:,1]*matrix[:,0,0]-forcing[:,0]*matrix[:,1,0])/denom
    alternate=response[:,:-1]+x[:,:-1]*a[:,None]+y[:,:-1]*b[:,None]
    original=F.connect(h,m,signal)
    difference=float(np.max(abs(alternate-original)/(1+abs(original))))
    assert difference<1.e-9 and np.isfinite(original).all()
    return original[:,F.S],difference,float(min(abs(denom)))


if __name__=='__main__':
    d,h,q=load(Path(sys.argv[1]),'--fresh'in sys.argv)
    print('wet_host.py',q['cache_hash'],d['matched_feedback_ohm'],flush=True)
