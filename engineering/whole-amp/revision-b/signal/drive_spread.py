"""Test both signs of each of the four film errors and both stray capacitors independently."""
from pathlib import Path
import sys
import json
import numpy as np
from itertools import product
from drive_response import f,b,rewrite,frequencies


def tolerance(d,settings):
    text=d
    for (ref,value,suffix),setting in zip([('C8a',47,'n'),('C8b',47,'n'),('Cdba',470,'n'),
            ('Cdbb',470,'n'),('CGmid',10,'p'),('CTmid',10,'p')],settings,strict=True):
        old,=[s for s in text.splitlines() if s.startswith(ref+' ')]
        base=old.rsplit(' ',1)[0]
        assert old==base+' '+str(value)+suffix
        text=text.replace(old,base+' '+str(setting)+suffix)
    return text


def test(folder):
    deck=f.base(folder)
    leads={label:''.join(f.network(c,c/2,[f'RV{n}']) for n,c in enumerate(b.BUDGETS[label],1)) for label in ('mixed','relaxed')}
    films=list(product(*([(44.65,49.35)]*2+[(446.5,493.5)]*2+[(10,20)]*2)))
    result=[]
    for i,(cfg,knobs) in enumerate(b.settings()):
        if cfg['channel']!='dirty':continue
        for mode in ('normal','unity'):
            native=f.wired(deck,**cfg,individual=knobs,source=mode,version='native')
            y0,_,ref,h=f.run(native,extra=True)
            d=rewrite(f.wired(deck,**cfg,individual=knobs,source=mode),47,470,10)
            for label,wire in leads.items():
                slots={str(a):dict(worst=0.,within_one=0) for a in (20,40,65,100)}
                for parts in films:
                    y,_,digest,h1=f.run(tolerance(d,parts)+wire,extra=True)
                    assert np.array_equal(h,h1)
                    cases={k:frequencies(y[k],y0[k],h) for k in ('low','external_send')}
                    for edge,slot in slots.items():
                        terminal=max(cases,key=lambda k:abs(cases[k][edge]['dB']))
                        score=cases[terminal][edge]
                        n=abs(score['dB'])
                        if n<=1.:slot['within_one']+=1
                        if n>slot['worst']:slot.update(worst=n,conditions=parts,port=terminal,hash=digest,**score)
                result.append(dict(setting=i,mode=mode,profile=label,reference=ref,checks=slots))
        print('complete',i,len(result)*64,flush=True)
    assert len(result)==396 and len(films)==64
    for label in leads:
        rows=[r['checks']['100'] for r in result if r['profile']==label]
        print(label,max(q['worst']for q in rows),sum(q['within_one'] for q in rows),flush=True)
    z=dict(hardware_verified=False,order='C8, C131, C140, C141 in nF then the gain and tone midpoint loads in pF. Sweep independently. Use 120 points per decade. Compare both terminals with the original control circuit at the same setting.',profiles={k:b.BUDGETS[k]for k in leads},films=films,cases=len(result)*64,results=result)
    (f.OUT/'drive-spread.json').write_text(json.dumps(z,allow_nan=False)+'\n')


if __name__=='__main__':test(Path(sys.argv[1]))
