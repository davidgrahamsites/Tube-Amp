"""Use the original three 400 ms blocks with a full-width 0.2 percent request."""
from pathlib import Path
from unittest.mock import patch
import sys
from feed_fixture import c,direct,steady,changed,stamp
import feed_rating
import command_edges as markers
np=c.np
PROBES=('i(e.xpre.xref.e_k)','i(e.xpre.xref2.e_k)','@b.xpre.breg[i]',
         'v(xpre.gref)','v(xpre.gref2)','v(xpre.g)','v(xpre.g2)','v(xpre.mid)','v(xpre.s)')
NAME='full.json'
KEY='full'

def check_gates(t,read):
    first=int(np.searchsorted(t,.2))
    def get(name):
        z=read(name)
        assert len(z)==len(t)and np.isfinite(z).all()
        return z[first:]
    def span(z):return [float(np.min(z)),float(np.max(z))]
    regulator=get(PROBES[2])
    power=regulator*get('v(cb506_regdiff)')+50.e-6*(get('v(cb506_regdiff)')+1.25)
    base=get('v(b_pre)')
    rows=[]
    for j in range(2):
        current=-get(PROBES[j])
        diff=get(PROBES[3+j])-base
        gate=get(PROBES[5+j])-get(PROBES[7+j])
        rows.append(dict(cathode_A=span(current),reference_V=span(diff),gate_V=span(gate),
                   max_abs_gate_V=float(np.max(abs(gate))),max_cathode_W=float(np.max(current*diff))))
        del current,diff,gate
    tests=dict(cathode=all(r['cathode_A'][0]>=35e-6 and r['cathode_A'][1]<=.1 for r in rows),
      reference=all(r['reference_V'][0]>2.5 and r['reference_V'][1]<=36 for r in rows),
      gate=all(r['max_abs_gate_V']<20 for r in rows),
      current=bool(min(regulator)>=.005),power=bool(max(power)<=.625))
    return dict(start_s=.2,references=rows,regulator_A=span(regulator),regulator_W=span(power),tests=tests)

def run(root,verify):
    paired=feed_rating.compare(root,True)
    assert paired['eligible_to_simulate_full_width']
    inputs=stamp(__file__,c.STORE/'pair.json',feed_rating.__file__,markers.__file__)
    acquire=direct.acquire
    def measure(t,read,record):
        points,data=acquire(t,read,record)
        data['gate_trial']=check_gates(t,read)
        data['trigger']=markers.measure(t,read('v(envelope)'),record['schedule_s'],400,100000,1.002)
        return points,data
    with changed(),patch.object(direct,'PROBES',direct.PROBES+PROBES),patch.object(direct,'acquire',measure):
        if verify:result=c.ph.read(c.STORE/NAME)
        else:
            result=direct.solve(root,KEY)
            result.update(inputs)
        direct.verify(root,KEY,result)
    assert all(result[k]==v for k,v in inputs.items())
    assert result['ratio']==1.002 and result['width_ms']==100
    measured=result['output']['trigger']
    for a,b in zip(measured,markers.synthetic(100000,400,1.002),strict=True):
        assert all(a[k]==v for k,v in b.items()if k!='errors')
        assert max(a['errors'])<markers.EPS and len(a['errors'])==3
    c.write(NAME,result,verify)
    print('repeated.py',result['output']['gate_trial'],flush=True)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    root=Path(sys.argv[1])
    if '--preview'in sys.argv:
        with changed():
            circuit,meta=direct.build(root,KEY)
            assert 'RB1 IN RBMID 99000' in circuit and meta['ratio']==1.002
            print('repeated.py dry',meta['command'],markers.check())
    else:run(root,'--check'in sys.argv)
