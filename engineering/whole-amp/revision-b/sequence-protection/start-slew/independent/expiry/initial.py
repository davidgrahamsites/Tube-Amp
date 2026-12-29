"""Repeat the operating-point initialization only for all archived transient decks."""
import trial as x,check_expiry as checked
import hashlib,json
from meter import SAVE

def audit(r):
    p=r['case']
    net=x.build(p)
    assert hashlib.sha256(net.encode()).hexdigest()==r['sha256']
    sp=x.sp
    sp.logs.clear()
    sp.load(net)
    try:
        step=p.get('ns',100)*1e-9
        sp.cmd(SAVE)
        sp.cmd('stop after 1')
        sp.cmd(f"tran {step} {p['ms']*1e-3} 0 {step}")
        t=sp.vector('time')
        v=sp.vector('v(pre)')
        assert len(v)>0 and len(v)<100 and t[0]==0,(len(v),t[:3],sp.logs[-10:])
        return dict(index=r.get('index'),case=r['group'],requested_V=p['initial'],first_V=float(v[0]),
                    error_V=float(v[0]-p['initial']),sha256=r['sha256'])
    finally:
        sp.cmd('delete all')
        sp.cmd('destroy all')
        sp.cmd('remcirc')
def main():
    records={}
    for name,rows in [('pilot',checked.load('pilot')),('replay',checked.lanes('replay')),
                   ('challenge',checked.lanes('challenge')),('markers',checked.load('markers'))]:
        group=[audit(r)for r in rows]
        print(name,len(group),min(g['error_V']for g in group),
            [(i,r['error_V']) for i,r in enumerate(group)if abs(r['error_V'])>.001],flush=True)
        records[name]=group
    (x.E/'initial.json').write_text(json.dumps(records,indent=1,allow_nan=False)+'\n')
if __name__=='__main__':main()
