"""Reject a bypass jammed before RUN. Use the original loaded fixture before the transfer."""
import proportional as p
from pilot import E,sp,np
import json,hashlib,sys
def test(phase,contact):
    cfg=dict(p.cases.C,phase=phase,contact=contact,at=0)
    deck=p.deck(cfg)
    sp.load(deck)
    try:
        sp.cmd('save v(r4hold) v(rejectp) v(front) v(pwindow) v(idlewin) v(branchp)')
        sp.cmd('tran 50n 99u 0 50n')
        t=np.asarray(sp.vector('time'))
        assert abs(t[-1]-99e-6)<1e-10
        def x(n):return np.asarray(sp.vector('v('+n+')'))
        active=t>2e-6
        high=(x('pwindow')>.5)&active
        low=(x('idlewin')>.5)&active
        off=np.flatnonzero(x('r4hold')<.5)
        trig=np.flatnonzero(x('rejectp')>.501)
        return dict(contact=contact,phase=phase,sha=hashlib.sha256(deck.encode()).hexdigest(),
            initial=x('r4hold')[0],end=x('r4hold')[-1],jam_detect_us=t[trig[0]]*1e6 if len(trig) else None,
            off_us=t[off[0]]*1e6 if len(off) else None,max_off_drop=max(x('branchp')[low]),
            min_on_drop=min(x('branchp')[high]),initial_shunt=max(x('front')[t<9e-6]))
    finally:sp.cmd('destroy all');sp.cmd('remcirc')
if __name__=='__main__':
    rows=[test(phase,contact)for phase in (0,9,19,29,39)for contact in (0,1,None)]
    for r in rows:print(r['phase'],r['contact'],r['initial'],r['end'],r['off_us'])
    assert all(r['initial']>.99 and (r['end']>.99 if r['contact']==None else r['end']<.01 and r['off_us']<80)for r in rows)
    if '--save'in sys.argv:(E/'enable.json').write_text(json.dumps(rows,allow_nan=False,indent=1)+'\n')
    assert rows==json.loads((E/'enable.json').read_text())
