"""Check a local pretest by resistance ratio before voltage release."""
from itertools import product
from math import exp
def study():
    accepted=[]
    # All readings are ratios to the floating test supply. Include comparator error.
    for fault in ('normal','closed','open','one_short','one_open','no_source','no_probe','leg_short','no_return'):
        for r,rt,r_on,rail,err,leak in product((95,105),(1138.5,1161.5),(.3,2),(4.6,5.5),(-.004,.004),(0,250e-6)):
            effective={'one_short':r*2/3,'one_open':2*r,'no_probe':1e10,'leg_short':.01}.get(fault,r)
            if fault=='no_return':effective=1e10
            readings=[]
            for inserted in (False,True,False):
                close=not inserted
                if fault=='closed':close=True
                if fault=='open' or fault=='no_return':close=False
                resistance=1/(1/effective+(1/r_on if close else 0))
                # Allow positive drain leakage through the off switch. Test isolated from other loads.
                sink=0 if close else leak
                eq=1/(1/rt+1/resistance)
                end=0 if fault=='no_source' else max(0,(rail/rt-sink)*eq)
                if readings:
                    end+=(readings[-1]-end)*exp(-10e-6/(eq*300e-12))
                readings.append(end)
            a,b,c=[x/rail+err for x in readings]
            passed=max(a,c)<.015 and .0644<b<.098
            accepted.append(dict(group=fault,read=b,low=max(a,c),passed=passed,source_mA=1000*rail/rt))
    out={}
    for fault in sorted(set(row['group']for row in accepted)):
        z=[x for x in accepted if x['group']==fault]
        out[fault]=dict(n=len(z),allowed=sum(x['passed']for x in z),low=min(x['read'] for x in z),
               high=max(x['read']for x in z),max_return=max(x['low']for x in z),max_mA=max(x['source_mA']for x in z))
    return out
if __name__=='__main__':
    for k,x in study().items():print(k,x['allowed'],x['low'],x['high'])
