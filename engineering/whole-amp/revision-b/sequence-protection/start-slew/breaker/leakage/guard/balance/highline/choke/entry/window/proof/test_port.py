"""Simulate a floating test source before any AC command in the existing high-line model."""
from pathlib import Path
import sys,json
from hashlib import sha256
from itertools import product
import numpy as np
HERE=Path(__file__).resolve().parent
E=HERE/'evidence'
sys.path.insert(0,str(HERE.parent))
import active,front_study
from early_gate import indicated_peak

FAULTS=['normal','first_short','last_short','missing','missing_added','weld0','weld1','weld2',
        'short','early0','early1','early2','no_test','stuck_high','low_compliance']
LEVELS=[0,12,24,12,0]
TIMES_MS=[.85,2.85,4.85,6.85,10.85]
specs=list(product(FAULTS,(-1,1),(-1,1),(-1,1)))
# Independently apply the resistor tolerance, source-current error and leakage direction.
def net(case):
    fault,c,gain,leak=case
    line=132 if c<0 else 242
    with active.revise('fixed',line):
        e=active.e
        deck=e.entry(e.test.expected(line,6.8 if c<0 else 9.2,65.4925 if c<0 else 88.6075),when=1.106)
    def replace(name,value):
        nonlocal deck
        was,=[s for s in deck.splitlines() if s.startswith(name+' ')]
        deck=deck.replace(was+'\n',' '.join(was.split()[:3])+' '+str(value)+'\n')
    replace('Vline',0)
    for k in ['Rstartup','Rlead','Rstage0']:
        val=(180 if k=='Rstage0' else 680)*(1+.01*c)
        if (fault,k) in [('first_short','Rstartup'),('last_short','Rlead')]:val=val/2+.5
        if (fault,k)in [('missing','Rstartup'),('missing_added','Rlead')]:val=1.e9
        if (fault,k)==('short','Rstartup'):val=.5
        replace(k,val)
    for i,name in enumerate(['Vlead','Vstage0','Vallow']):
        value='0'
        if fault==f'weld{i}':value='1'
        if fault==f'early{i}':value='PWL(0 0 .0036 0 .00361 1)'
        replace(name,value)
    high=(44. if gain<0 else 48.) if fault!='low_compliance' else 22.
    scale=1.+.02*gain
    cmd='PWL(0 0 1m 0 1.02m 1 3m 1 3.02m 2 5m 2 5.02m 1 7m 1 7.02m 0)'
    if fault=='no_test':cmd='0'
    if fault=='stuck_high':cmd='2'
    # Limit at the test terminals. Include a 1 V regulation transition and
    # explicit divider load. Up to 100 uA additional load or injected error.
    port=f"""Vproof pc 0 {cmd}
Bproof main pl i=V(pc)*{.012*scale}*min(1,max(0,{high}-V(charge,main)))
Vproofread pl charge 0
Rproof_div charge main 601k
Cproof charge main {1e-10 if c<0 else 1e-9}
Bproof_error main charge i={leak*.0001}*min(1,V(pc))*min(1,max(0,{high}-V(charge,main)))
"""
    assert deck.count('\n.end\n')==1
    return deck.replace('\n.end\n','\n'+port+'.end\n')

def run(case,step):
    body=net(case)
    sp=active.e.simulate.sp
    sp.load(body)
    sp.cmd('save v(main) v(charge) v(pc) i(vproofread) i(lch)')
    end=.011
    sp.cmd(f'tran {step} {end} 0 {step} uic')
    t=np.asarray(sp.vector('time'))
    assert abs(t[-1]-end)<1.e-8 and min(np.diff(t))>0,sp.logs[-5:]
    def r(k):return np.asarray(sp.vector(k))
    main=r('v(main)')
    v=r('v(charge)')-main
    a=r('i(vproofread)')
    marks=[]
    for when in TIMES_MS:
        samples=(t>=.001*when-.0002)&(t<=.001*when)
        assert samples.sum()>10
        marks.append(dict(end_ms=when,span_V=[min(v[samples]),max(v[samples])],
                     span_mA=[1000*min(a[samples]),1000*max(a[samples])]))
    return dict(case=case,marks=marks,max_V=max(abs(v)),bank_V=max(abs(main)),
        choke_A=max(abs(r('i(lch)'))),port_W=max(abs(v*a)),port_J=float(np.trapezoid(v*a,t)),
        step_s=step,sha256=sha256(body.encode()).hexdigest())

def path(i):return E/f'test-{i:03d}.json'

if __name__=='__main__':
    assert __debug__
    i=int(sys.argv[1])
    r=run(specs[i],float(sys.argv[2]))
    data=json.dumps(r,indent=1,allow_nan=False)+'\n'
    if sys.argv[3:]==['--save']:path(i).write_text(data)
    assert path(i).read_text()==data
    print(i,r['case'],[round(m['span_V'][0],4)for m in r['marks']],r['bank_V'],r['choke_A'])
