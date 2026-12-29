"""Use the same verified operating point. Screen a small installed-capacitance correction."""
from pathlib import Path
from hashlib import sha256
import sys,json
import front as f
from seed_front import witness
D=Path(__file__).resolve().parent


def signed():
    from small_check import Q
    return {'D:'+Q.name:sha256(Q.read_bytes()).hexdigest()}|{p.name:sha256(p.read_bytes()).hexdigest() for p in
               [D/'front.json',D/'seed_front.py',D/'small_check.py',Path(__file__)]}


def tune(side,a):
    setup=(side,a['supply_V'],a['pedal_V'])
    vref,_=f.ac(f.deck(*setup,'E'))
    assert max(abs(abs(vref)-a['E_gain']))<1e-8
    rows=[]
    for rs,c,r,delta in [(22.5,470.,4.7,0.),(22.5,470.,4.7,.27),
                         (19.5,470.,4.7,.27),(10.,440.,4.935,.27),(22.6,500.,4.465,.27)]:
        b=f.deck(*setup,'run',series=rs,capacitor=c,rpark=r*1e6)
        if delta:b=b.replace('.end',f'Cadd pluslp eqmid {delta}p\n.end')
        v,_=f.ac(b)
        ratio=abs(v/vref)
        r1=a['trim_before_ohm']
        r2=float(next(q for q in b.splitlines()if q.startswith('RLOW2 ')).split()[-1])
        trim=r2/((1+r2/r1)/ratio[1]-1)
        z=b.replace(f'RLOW1 invlow 0 {r1}',f'RLOW1 invlow 0 {trim:.12g}')
        assert z!=b
        vv,_=f.ac(z)
        rows.append(dict(series_ohm=rs,Cpin_pF=c,park_Mohm=r,Cg_increase_pF=delta,
                         trim_ohm=trim,error_pct=(100*(abs(vv/vref)-1)).tolist()))
    return rows


def report():
    ref=json.loads(f.DEST.read_bytes())
    assert ref['sha']==f.signed()
    return dict(scope='Input only. Tested numerical operating points and trim sensitivity.',
               hardware_verified=False,release=False,sha=signed(),dc=witness(),
               trial={k:tune(k,v)for k,v in ref['ac'].items()})


if __name__=='__main__':
    if sys.argv[1:]!=['--solve']:raise SystemExit('Use --solve for the isolated input model')
    results=report()
    (D/'trim.json').write_text(json.dumps(results,allow_nan=False,indent=1)+'\n')
    for k,v in results['trial'].items():
        for row in v: print(k,row['trim_ohm'],row['error_pct'])
