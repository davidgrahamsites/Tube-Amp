"""Read-only model adapter for the powered T05 receiver. Run AC only on three decks."""
import json
import sys
from hashlib import sha256
from pathlib import Path

D = Path(__file__).resolve().parent
R = D.parent
W = R.parent
S = R / 'signal'
SIM = W / 'simulation'
SCREEN = R / 'evidence/choke-screen.json'
LEGACY = SIM / 'return-common-carrier.json'
FREQ = (376000, 400000, 424000)
ORDERS = (1, 3, 5, 7, 9)
TARGET = D / 'evidence/load.json'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def save(path, value):
    temp = path.with_suffix('.new')
    temp.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=1)+'\n')
    assert read(temp) == value
    temp.replace(path)


def ac(sp, deck, hz, names):
    def phasor(ref):
        x, = sp.vector(ref)
        return [float(x.real), float(x.imag)]
    sp.load(deck)
    try:
        sp.cmd('op')
        for f in hz:
            sp.cmd(f'ac lin 1 {f} {f}')
            yield dict(hz=f, **{key:phasor(ref) for key,ref in names.items()})
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def control(row):
    # Assign opposite L, C and DCR extremes explicitly for the two direct controls.
    q = row['request']
    assert q['part'] == '744325650'
    plus, minus = ((.0141238125, .0172624375) if q['side']==0 else (.0114710625, .0140201875))
    return dict(Rbridgep=q['switch_ohm']+plus, Rbridgen=q['switch_ohm']+minus,
                Lfilterp=6.487e-6, Lfiltern=6.513e-6, Cfilterp=679.32e-9, Cfiltern=680.68e-9,
                **row['fit']['winding'])


def capture(folder):
    sys.path.insert(0,str(S))
    import return_model as rm
    base = rm.original(folder)
    nominal = rm.fixture_hash(base)
    assert nominal == '222b1a8b5aebf0fc1933a71e247d26ec0cd15d573b2a618b264db835cd1d5f22'
    sp = rm.m.sp
    change = rm.trial.change
    off = change(base, 'VINPUT pedal 0 DC 0 AC 1','VINPUT pedal 0 DC 0 AC 0')
    bridge = off[off.index('Esrcp '):off.index('RDRV driver8')].rstrip('\n')
    assert len(bridge.splitlines()) == 15 and bridge.endswith('Rhighcopper winding port 172.5')
    probe = off.replace(bridge,'Vporttest port 0 DC 0 AC 1')
    assert 'Cport port' not in probe and 'RBLEED port 0 680k' in probe
    points = list(ac(sp,probe,[f*k for f in FREQ for k in ORDERS],
                     dict(v='v(port)', h='v(fx_return)', i='i(vporttest)')))
    loads = []
    for p in points:
        assert abs(complex(*p['v']) - 1.) < 1e-9 and p['i'][0] < 0
        loads.append(dict(hz=p['hz'], admittance_S=[-n for n in p['i']], receiver_per_V=p['h']))
    controls = []
    for case,f in [('1000-0.7-0-20000-1200',376000), ('0-0.5-1-20000-1200',424000)]:
        row, = [v for v in read(SCREEN)['cases'] if v['case']==case]
        deck = off
        for leg, gain in [('p','5'),('n','-5')]:
            deck = change(deck, f'Esrc{leg} src{leg} 0 signal 0 {gain}', f'Vtest{leg} src{leg} 0 DC 0 AC 1')
        if row['request']['pf']:
            deck = change(deck,'.end','Cport port 0 1000p\n.end')
        values = control(row)
        for ref,x in values.items():
            deck = rm.replace(deck,ref,x)
        sample, = ac(sp,deck,[f],dict(vp='v(fp)',vn='v(fn)', ip='i(lfilterp)', ine='i(lfiltern)',
                                      port='v(port)',receiver='v(fx_return)'))
        controls.append(dict(case=case, deck=rm.fixture_hash(deck), elements=values, sample=sample))
    print('sample.py', len(points), 'receiver points,', len(controls), 'direct controls')
    return dict(adapter_sha256=digest(Path(__file__)), runtime_sha256=digest(Path(sp.__file__)),
                models=read(SIM/'mable-parallel-108-rating.json')['vendor_model_sha256'],
                original=nominal, receiver=rm.fixture_hash(probe), samples=loads, checks=controls,
                scope='KiCad ngspice. One 1 V receiver probe with no extra Cport and two independent in-phase 1 V bridge controls. Linearized AC. No transient or board measurement.',
                hardware_verified=False, release=False)


if __name__=='__main__':
    save(TARGET,capture(Path(sys.argv[1])))
