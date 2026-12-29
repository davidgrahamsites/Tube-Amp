"""Use the held current to set a bounded pulse threshold. Keep the independent clocks."""
import timeout as timer,extend
from timeout import w,cases,patch,a,sys
def deck(p):
    if not p.get('oc',True):return w.origin(p)
    d=timer.deck(p)
    line=next(x for x in d.splitlines() if x.startswith('Vtripref pthreshold '))
    # High threshold for the fault trials. Keep the absolute noise floor.
    return a.swap(d,line,f"Btripref pthreshold 0 V=max({p.get('floor_V',.012)},V(memoryp)*{p.get('ratio',.042)})")
def trials(group):
    if group=='main':yield from w.plan('checked')
    elif group=='resist':yield from w.plan('series')
    elif group=='range':yield from extend.family()
    elif group=='jammed':yield from w.plan('jam')
    elif group=='timers':yield from timer.plan()
    elif group=='edges':yield from w.plan('lag')
    elif group=='stress':yield from w.plan('controls')
    else:raise ValueError(group)
if __name__=='__main__':
    group=list(trials(sys.argv[1]))
    with patch.object(cases,'cases',lambda _:group),patch.object(cases,'attempt',w.attempt),patch.object(w,'deck',deck):
        cases.run(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))
