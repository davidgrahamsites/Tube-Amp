"""Check J4 preset loading, burst exposure, and tolerance at fixed gain and release timing."""
from hashlib import sha256
from pathlib import Path
from itertools import product
from unittest.mock import patch
import json
import sys
import jack_preset as test
from jack_preset import rm,event


def selected():
    # The signal bursts are separate 1 kHz events on an already connected plug.
    # The charging contact stays on until well after the tone stops.
    for amplitude in (100,1350):
        for r in (0,330):
            yield 'burst',amplitude,r,0,1,1,1,1
    # The 1,470 pF trial and fixed gain remain in all cases.
    for level in (10,-10):
        for input_scale,output_scale,port in product((.93,1.07),(.93,1.07),(.8,1.2)):
            yield 'insert',level,330,0,input_scale,output_scale,port,2
    # Check the proposed contact range with both polarities of switch injection.
    for level,r,charge in product((-10,10),(300,360),(-100,100)):
        yield 'insert',level,r,charge,1,1,1,2
    for level in (-10,10,0):
        yield 'insert',level,330,0,1,1,1,1


def one(folder,base,case,hashes):
    kind,amp,r,q,ci,co,load,step=case
    build=event.jack.build
    def edited(d,mode,level,action):
        assert action=='insert' and mode=='hold receivers'
        return build(d,mode,level,kind)
    with patch.object(event.jack,'build',edited):
        d=event.change(base,amp,30000,1000,True)
    d=test.contact(d,r,q,10)
    for ref,value in (('Ccouple',2.2e-6*ci),('Ceqchip',1.5e-6*co),('Reqchip',60e3*load),('Clpfb',1470.e-12)):
        d=rm.replace(d,ref,value)
    assert ('Binput pedal' in d)==(kind=='burst')
    spec=dict(event=kind,amplitude_mV=amp,contact_ohm=r,switch_pC=q,input_scale=ci,
              output_scale=co,load_scale=load,step_us=step,deck=rm.fixture_hash(d))
    key=sha256(json.dumps([hashes,spec],sort_keys=True).encode()).hexdigest()
    cache=folder/('preset-load-'+key[:20]+'.json')
    if cache.exists() and (row:=json.loads(cache.read_text()))['key']==key:return row
    print('load',case,flush=True)
    try:
        data=test.record(d,step,r,10.,30.,1.)
    except (AssertionError,RuntimeError) as exc:
        if 'timestep too small' not in str(exc).lower() and 'aborted' not in str(exc).lower():raise
        data=dict(incomplete=str(exc)[:600])
    row=dict(key=key,spec=spec,data=data)
    cache.write_text(json.dumps(row,allow_nan=False))
    print('result',data.get('peak_path_A'),data.get('release',{}).get('signed_V'),flush=True)
    return row


def main(folder):
    base,leg,rms,hashes=test.setup(folder)
    hashes[Path(__file__).name]=sha256(Path(__file__).read_bytes()).hexdigest()
    cases=list(selected())
    assert len(cases)==31 and len(set(cases))==31
    runs=[one(folder,base,case,hashes) for case in cases]
    out=dict(rows=runs,release=False,hardware_verified=False,hashes=hashes,leg_ohm=leg,
        original_1500pF_Vrms=rms,scope='Fixed R909 after initial 1,500 pF setup. Use 1,470 and 820 pF here. Both receivers held from start. Open preset at 10 ms. Release both at 30 ms with a 1 ms ramp. Burst is a separate signal on a connected plug. No audibility or hot-plug limit.')
    (event.E/'jack-load.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    print('saved',len(runs),sum('incomplete' in r['data'] for r in runs),flush=True)


if __name__=='__main__':main(Path(sys.argv[1]))
