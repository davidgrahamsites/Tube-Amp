"""Inspect operating points of the saved cases that needed a solver retry."""
import json,sys,numpy as np
from feed import build,E,sp

def verify():
    rows=[]
    for stage in ('replay','final'):
        for side in (0,1):
            for r in json.loads((E/f'{stage}-{side}.json').read_text()):
                if r.get('attempts',1)<2:continue
                print(stage,side,r['i'],r['p'].get('solver'),flush=True)
                p=r['p']
                d=build(p)
                sp.load(d)
                try:
                    nodes='aftercut supply screen control lat hold r4hold r4gate3 pre'
                    sp.cmd('save '+' '.join('v('+n+')' for n in nodes.split()))
                    dt=p.get('step',100)*1e-9
                    sp.cmd(f'tran {dt:.13g} 0.0006 0 {dt:.13g}')
                    def v(name):return np.asarray(sp.vector('v('+name+')'))
                    t=np.asarray(sp.vector('time'))
                    assert len(t)==r['samples'] and t[-1]==r['end_s']
                    assert max(v('pre'))==r['peak_V']
                    assert max(abs(v('control')))<13
                    s=(t>=80e-6)&(t<99e-6)
                    gs=v('r4gate3')-v('supply')
                    ext={n:[float(min(v(n)[s])),float(max(v(n)[s]))]for n in nodes.split()}
                    ext['reserve_drive']=[float(min(gs[s])),float(max(gs[s]))]
                    print({k:round(v[0],3)for k,v in ext.items()},flush=True)
                    assert min(ext[n][0]for n in ['screen','supply','aftercut'])>545,ext
                    assert 8<min(gs[s])<=max(gs[s])<12.5,ext
                    assert ext['control'][0]>8 and ext['lat'][0]>.95,ext
                    rows.append(dict(run=stage,side=side,index=r['i'],envelope=ext))
                finally:
                    sp.cmd('destroy all')
                    sp.cmd('remcirc')
    return rows
if __name__=='__main__':
    rows=verify()
    f=E/'retries.json'
    if sys.argv[1:]==['--save']:f.write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
    assert rows==json.loads(f.read_text())
    print('Checked',len(rows),'solver retries')
