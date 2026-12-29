"""Check the supervisor interface, tracking reserve and reduced bleed resistance."""
from trial import chosen,plans
from expiry_lanes import solve
import sys

def cases():
    for i,(k,p) in enumerate(plans()):
        if i in (0,1,6,7,8,9,49,50,55) or k=='phase':
            yield 'qualified',dict(p,supervisor_us=10)
    for law in ('fet',1,3):
        yield 'current',chosen(event='rise',initial=285.424,oc=True,limit=2.18,law=law)
        yield 'empty',chosen(event='rise',initial=0,oc=True,limit=2.18,law=law)
    for law in ('fet',1,3):
        yield 'tracking',chosen(event='rise',initial=285.424,ms=3.5,force='dc',law=law,od=.021)
    for rb in (4300,4020,3900):
        yield 'faster',chosen(rb=rb,force='dc',ns=25)
        for weak in (True,False):
            yield 'power',chosen(rb=rb,event='boot',ms=.9,weak=weak,minimum=True,cap=3.8 if weak else 6.8,
                failed='',bleed='',short_ch=False,oc=True,corner=0,od=0.,limit=2.,force=False)
    yield 'restart_guard',chosen(force=False,failed='',bleed='',clear_fault=True,ms=.64)
    yield 'missing',chosen(force=False,event='transient_loss',failed='',bleed='',ms=.75)
    yield 'weak_guard',chosen(weak=True,cap=3.8)
    yield 'weak_dc',chosen(weak=True,cap=3.8,force='dc')
    yield 'early',chosen(ms=.85,event='boot',oc=True,force=True,weak=True,failed='',bleed='',cap=3.8,short_ch=False)
    yield 'early_block',chosen(ms=.85,event='boot_block',oc=True,force=True,weak=True,failed='',bleed='',cap=3.8,short_ch=False)

if __name__=='__main__':
    solve(cases,int(sys.argv[1]),'challenge')
