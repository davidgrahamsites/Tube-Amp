"""Find a genuine DC operating point with the archived TI model. No forced initial condition."""
import re
from small_check import deck
from front import sp


def point(net,options='itl1=500',approx=False):
    sp.logs.clear()
    sp.load(net)
    try:
        sp.cmd('optran 0 0 0 20n 50u 0' if approx else 'optran 1 0 0 0 0 0')
        sp.cmd('option '+options+' itl4=300 method=gear')
        sp.cmd('op')
        ok=any('No. of Data Rows : 1' in l for l in sp.logs)
        if not ok:return {},[l[:118] for l in sp.logs[-4:]]
        old=sp.logs.copy()
        sp.logs.clear()
        sp.cmd('display')
        nodes={}
        for s in sp.logs:
            m=re.match(r'^stdout\s+(\S+)\s+:\s+voltage',s,re.I)
            if not m:continue
            name=m.group(1)
            if name.startswith('v('):name=name[2:-1]
            if re.fullmatch('[a-z0-9_.$:]+',name,re.I):
                nodes[name]=float(sp.vector('v('+name+')')[-1])
        return nodes,[l[:110]for l in old if 'Warning' in l]
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')



def suggest(net,hints,ident=''):
    extra=['.nodeset v('+name+')='+str(v) for name,v in hints.items()if name.startswith(ident)]
    return net.removesuffix('.end')+'\n'+'\n'.join(extra)+'\n.end'


def witness():
    net=deck(False)
    data={}
    for name,rc,rv in [('bare',None,None),('startup',None,None),('hints',7.5,0.),('offset',8.434,.00012)]:
        n=net if rc is None else suggest(net,{'xmid.clamp':rc,'xfilter.clamp':rc,'xlow.n4200302':rv})
        a,w=point(n,'itl1=100',name=='startup')
        record={k:a[k]for k in ['eqref','eqmid','bias5','eq2_out','low']if k in a}
        if rc is not None:
            assert len(record)==5 and not w and abs(a['eqmid']-7.5)<.002
        data[name]=dict(point_V=record,warning=w[-2:],accepted=rc is not None,
                       clamp_hint=rc,low_hint=rv)
    return data


if __name__=='__main__':
    print(witness())
