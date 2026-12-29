"""Check current already flowing before the fault, slow fault arrival and direct controls."""
from circuit import a,deck
from testfeed import original

def ramp(p):
    d=deck(p)
    if 'prior' in p:
        # Transfer a prior independent load to the failed path at the same instant.
        d=a.swap(d,'.end',f"Btransfer protectedfeed 0 I=V(protectedfeed)*{p['prior']}m/{p['bus']}*(1-V(short))\n.end")
    if 'rise' in p:
        source="Sfault protectedfeed load short 0 THROUGH"
        # Equivalent 646.01 ohm path with linear rise of conductance.
        d=a.swap(d,source,f"Blinear protectedfeed load I=V(protectedfeed,pre)*min(1,max(0,(time-100u)/{p['rise']}u))/646.01")
    return a.swap(d,'.end','.ic V(r4hold)=1 V(hold)=1 V(lat)=1 V(control)=10.986\n.end')
def sweep():
    for i in (118,122):
        for value in (5,10,15,20):
            yield i,'burden',dict(original[i][1],prior=value,edge=.4,tau=17)
        for value in (5,20,50,100):
            yield i,'ramp',dict(original[i][1],rise=value,edge=.4,tau=17)
