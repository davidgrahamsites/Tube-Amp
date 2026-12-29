"""Use the two extracted E input paths and a high-rail stress. Compare passive changes only."""
from pathlib import Path
import json,sys
from hashlib import sha256
import front as f
D=Path(__file__).resolve().parent


def signed():
    return {p.name:sha256(p.read_bytes()).hexdigest()for p in [Path(__file__),D/'front.json']}


def topology(side,v,pk,series,hz=1e3,trim=None):
    net=f.deck(side,v,pk,'E',hz)
    net=net.replace('Requpper eqv eqref 22k','Rcontact eqv cmd7 1\nCcontact eqv cmd7 150p\nRequpper cmd7 eqref 22k')
    if series:
        for suffix in 'pn':
            net=net.replace(f'Rshort{suffix.upper()} park{suffix} lin{suffix} 1m',
                   f'R{suffix}a park{suffix} lin{suffix} {series}')
    if trim is not None:
        src=next(k for k in net.splitlines()if k.startswith('RLOW1 '))
        net=net.replace(src,f'RLOW1 invlow 0 {trim:.12g}')
    assert ('RshortP' in net)==(not series)
    return net


def scan(side,v,pk,series):
    ref=f.deck(side,v,pk,'E')
    base,_=f.ac(ref)
    net=topology(side,v,pk,series)
    def value(n):return float(next(k for k in net.splitlines()if k.startswith(n+' ')).split()[-1])
    rlo,rup=value('RLOW1'),value('RLOW2')
    new,_=f.ac(net)
    ratio=abs(new/base)
    tuned=rup/((1+rup/rlo)/ratio[1]-1)
    trimmed=topology(side,v,pk,series,trim=tuned)
    end,peak=f.ac(trimmed)
    return dict(series_ohm=series,trim_before_ohm=rlo,trim_after_ohm=tuned,
        raw_error_pct=(100*(ratio-1)).tolist(),trim_error_pct=(100*(abs(end/base)-1)).tolist(),
        phase_deg=f.np.angle(end/base,deg=True).tolist(),peak_V=peak*pk)


def run():
    prev=json.loads(f.DEST.read_bytes())
    assert f.signed()==prev['sha']
    results=dict(scope='Input section only. No hardware, U2 supply ramp, bridge or winding model.',
                 release=False,operation_authorized=False,hardware_verified=False,
                 sha=signed(),trial={},wave={})
    for side,deck in prev['ac'].items():
        v,p=deck['supply_V'],deck['pedal_V']
        jobs=[scan(side,v,p,r)for r in (0,494.01,499,503.99,500)]
        results['trial'][side]=jobs
        for j in jobs:
            print('passive.py',side,j['series_ohm'],round(j['trim_after_ohm'],3),j['trim_error_pct'],flush=True)
        for hz in (1000,20000):
            t=topology(side,v,p,499,hz,jobs[2]['trim_after_ohm'])
            row=f.tran(t,hz)
            assert abs(row['start_V']['eqmid']-v/2)<.002
            assert abs(row['start_V']['eq2_out']-v/2)<.004
            results['wave'][f'{side}_{hz}']=row
    return results


if __name__=='__main__':
    if sys.argv[1:]!=['--solve']:raise SystemExit('Use --solve to run the local input model')
    (D/'passive.json').write_text(json.dumps(run(),indent=1,allow_nan=False)+'\n')
