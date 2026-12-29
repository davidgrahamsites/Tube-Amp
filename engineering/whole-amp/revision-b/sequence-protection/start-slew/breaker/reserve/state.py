"""Replay every retained fault. Record voltage envelopes over the entire transient."""
import numpy as np,sys,json
from unittest.mock import patch
from readings import solve,sp,E
from replay import jobs

def scan(p):
    data={}
    orig=sp.cmd
    def collect(txt):
        if txt.startswith('save '):
            txt+=' v(control) v(lat) v(hold) v(aftercut) v(screen) v(gate3) v(auxsource) v(neg) v(negb) v(r4secondary) v(r4local)'
        if txt=='destroy all':
            def v(n):return np.asarray(sp.vector('v('+n+')'))
            for n in 'control lat hold r4hold aftercut screen supply neg negb r4secondary r4input3 r4ref3 r4read_ref'.split():
                a=v(n)
                data[n]=[float(a[0]),float(min(a)),float(max(a))]
            for key,a in [('vgs3',v('gate3')-v('auxsource')),('vgs4',v('r4gate3')-v('r4auxsource')),
                      ('drv4',v('r4local')-v('supply'))]:
                data[key]=[float(a[0]),float(min(a)),float(max(a))]
        return orig(txt)
    with patch.object(sp,'cmd',collect):r=solve(p)
    return r,data

if __name__=='__main__':
    lane=int(sys.argv[1])
    original=json.loads((E/f'lane-{lane}.json').read_text())
    out=[]
    for i,(tag,p)in enumerate(jobs()):
        if i%2!=lane:continue
        row,bounds=scan(p)
        assert dict(index=i,group=tag,**row)==original[i//2],i
        print(i,bounds['control'][0],bounds['screen'][0],bounds['r4hold'][0],flush=True)
        out.append(dict(index=i,deck=row['deck'],bounds_V=bounds))
        (E/f'state-{lane}.json').write_text(json.dumps(out,allow_nan=False,indent=1)+'\n')

