"""Recreate the fixed-trim decks. Save the positive supply meter and integrate the bridge directly."""
from hashlib import sha256
from pathlib import Path
import sys
import json
import numpy as np
import trim_centered as center
from trim_centered import ft,rm,joint
import bridge_energy

E=rm.m.OUT
PARENT=E/'trim-centered.json'
REFERENCE=E.parent.parent/'simulation/return-mode-current.json'
NODES=('srcp','srcn','legp','legn','fp','fn','ex','aftercu','winding','port','fx_return')
RIG=rm.trial.run_waveform.__globals__['waveform'].__globals__['sp']


def sha(p):
    return sha256(Path(p).read_bytes()).hexdigest()


def capture(deck,hz,n):
    assert 'Veqsense eqv pos15 0' in deck and 'Requpper eqv eqref 22k' in deck
    assert 'VLV pos15 0 15' in deck
    sp=RIG
    step=1/(hz*n)
    sp.load(deck)
    try:
        sp.cmd("option itl4=300 method=gear")
        sp.cmd("save "+" ".join(f"v({n})" for n in NODES)+" i(veqsense)")
        sp.cmd(f"tran {step:.12g} {18/hz:.12g} 0 {step:.12g}")
        t=np.array(sp.vector("time"))
        if t[-1]<18/hz-1e-10:raise RuntimeError((hz,step,t[-1],sp.logs[-6:]))
        w={n:np.array(sp.vector(f"v({n})")) for n in NODES}
        w['filter_draw']=-np.array(sp.vector('veqsense#branch'))
        assert all(np.isfinite(y).all() and y.shape==t.shape for y in w.values())
        return t,w
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def rebuild(base,r):
    parts=dict(zip(rm.PARTS,r['corner']['after'],strict=True))
    for k,v in {**parts,**r['inputs']}.items():
        base=rm.replace(base,k,v)
    d=rm.replace(rm.trial.set_gain(base,r['RG_ohm'],r['bridge_db']),'RLOW2',r['RF_ohm'])
    assert rm.fixture_hash(d)==r['after_hash']
    out=rm.trial.change(d,'VINPUT pedal 0 DC 0 AC 1',rm.trial.signal_source('pedal',r['hz'],1.35))
    assert r['result']['solver']=='default'
    assert rm.fixture_hash(out)==r['result']['transient_sha256']
    return out


def record(d,name,hz,n):
    t,w=capture(d,hz,n)
    levels=rm.trial.levels(t,w['fx_return'],hz)
    cycles=[bridge_energy.record(t,w,hz,d,c) for c in (17,18)]
    for row in cycles:
        assert row['output_W']>0 and 0.<row['filter_A']<.01
    return dict(test=name,deck=rm.fixture_hash(d),hz=hz,n=n,samples=len(t),cycles=cycles,jr1=levels)


def inputs():
    return {p.name:sha(p) for p in [Path(__file__),Path(bridge_energy.__file__),PARENT,REFERENCE,
            Path(center.__file__),Path(ft.__file__),Path(rm.__file__),joint.OUT/'joint-lc-6.json']}


def run(folder):
    source=json.loads(PARENT.read_text())
    assert json.loads(REFERENCE.read_text())['rail_V']==15
    hashes=inputs()
    _,base=ft.fixture(folder,6)
    d=center.bridge(base,20,1.e10)
    rows=[]
    selected=[x for x in source['rows'] if x['plan']=='tight']
    assert len(selected)==8
    cache=folder/('draw-'+sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()[:16])
    cache.mkdir(exist_ok=True)
    for k in sorted(selected,key=lambda x:(-x['hz'],x['direction'],x['result']['steps'])):
        body=rebuild(d,k)
        hz=k['hz']
        n=k['result']['steps']
        tag=f"{hz}-{k['direction']}-{n}"
        path=cache/(tag+'.json')
        print('bridge_draw.py | read',tag,flush=True)
        if not path.exists():
            result=record(body,tag,hz,n)
            path.write_text(json.dumps(result,allow_nan=False))
        z=json.loads(path.read_text())
        assert z['deck']==rm.fixture_hash(body) and z['n']==n
        assert abs(k['result']['JR1']['fundamental_Vpk']-z['jr1']['fundamental_Vpk'])<1.e-5
        final=z['cycles'][-1]
        assert abs(final['rms_A'][0]-k['result']['primary_leg_Arms'])<2.e-5
        print(tag,final['output_W'],final['filter_A'],final['error_W'],flush=True)
        rows.append(z)
    assert len(rows)==8
    out=dict(hardware_verified=False,release=False,hashes=hashes,rows=rows,
        note='Centered 1470 pF and 820 pF calibration. Retain the TLV9152 meter at its own supply. Keep the original 1.35 V peak stimulus. Use both bridge leg powers before their series resistances. No carrier, core saturation or acoustic result.')
    (E/'bridge-draw.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
