"""Use full K signal path, a two-cycle ramp, then cycle 18 for the averaged driver."""
import sys,json
from circuit import k, trim_at, strong, parameters, net, E, ROOT, PARENT
import numpy as np

def run(label, case):
    from recipes import get
    p,cf,cg=get(label)
    t=trim_at(p,case,cg,cf)
    d=k.variant(net(p,case,'held',t,cg,cf),12500,'active')
    rows=[]
    # Probe the high winding as well as the downstream mixer.
    from unittest.mock import patch
    with patch.object(strong,'NODES_ALL', (*strong.NODES_ALL,'port')):
        for hz,n,amp in [(1000,600,.1),(1000,600,1.35),(20000,1200,1.35)]:
            z=strong.one(d,hz,n,amp)
            row={key:value for key,value in z.items() if key!='values'}
            for node in ('tip','fx_return','wind','port','speaker','bridge','leg_p_A','leg_n_A'):
                row[node]=z['values'][node]
            row['pass_window']=None if amp==.1 else bool(z['margin_V']>=0)
            rows.append(row)
            print(label,case,hz,amp,'mixer',row['fx_return']['fund'],'margin',row['margin_V'],flush=True)
    return dict(label=label,case=case,p=p,cf=cf,cg=cg,trim_ohm=t,deck=k.fingerprint(d),rows=rows,
                hardware_verified=False,release=False)

if __name__=='__main__':
    assert __debug__
    for tag in sys.argv[1:]:
        for load in k.ENDPOINTS:
            doc=run(tag,load)
            (E/(tag+'-'+load+'.json')).write_text(json.dumps(doc,allow_nan=False,indent=1)+'\n')
