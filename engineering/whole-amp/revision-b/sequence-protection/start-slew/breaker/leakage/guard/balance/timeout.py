"""Independent missing-window protection. Also force a halt with the switch in either position."""
import watch as w
from watch import pilot,sp,a,patch,cases,E
import sys,math
base=w.deck
def timeout(p):
    # Six analog timers. Monitor a stuck high and a stuck low on each command.
    z=['Vinitp primep 0 PWL(0 1 30u 1 30.02u 0)', '.model PRSW SW(Ron=100 Roff=1G Vt=.5 Vh=.002)']
    for n,node in enumerate(('bypass','pwindow','idlewin')):
        for up in (0,1):
            v=f'miss{n}{up}'
            timeout=p.get('delay_us',65)
            u=timeout/math.log(2)
            z += [f'R{v} triphi {v} {u}k',f'C{v} {v} 0 1n',
                  f'B{v} en{v} 0 V='+('1-' if up else '')+f'V({node})',
                  f'Sprime{v} {v} 0 primep 0 PRSW',f'S{v} {v} 0 en{v} 0 PRSW',f'S{v}off r4hold 0 {v} 0 CLEAR',f'.ic V({v})=0']
    return '\n'.join(z)
def deck(p):
    d=base(p)
    if p.get('stall') is not None:
        # Hold the three timing signals in one legal or illegal combination.
        for prefix,node,v in zip(('Vpulse','Vmeasuretime','Vreturn'),('bypass','pwindow','idlewin'),p['stall']):
            line=next(y for y in d.splitlines() if y.startswith(prefix+' '))
            raw=line.replace(' '+node+' ',' osc'+node+' ')
            d=a.swap(d,line,raw+f'\nBforce{node} {node} 0 V=V(osc{node})*(1-V(isolatep))+{v}*V(isolatep)')
    return a.swap(d,'.end',timeout(p)+'\n.end')
def plan():
    for phase in (0,9,19,29,39):
        for pattern in ('100','000','010','101','111','011','001','110'):
            yield phase,'stall',dict(cases.C,contact=int(pattern[0]),phase=phase,stall=pattern,delay_us=77)
    for phase in range(0,40,4):
        yield phase,'low_limit',dict(cases.C,phase=phase,delay_us=52)
if __name__=='__main__':
    with patch.object(cases,'cases',lambda _:plan()),patch.object(cases,'attempt',w.attempt),patch.object(w,'deck',deck):
        cases.run('clock',int(sys.argv[1]),2)
