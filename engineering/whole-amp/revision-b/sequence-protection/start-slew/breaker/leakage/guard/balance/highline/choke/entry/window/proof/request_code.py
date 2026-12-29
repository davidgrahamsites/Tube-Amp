"""Drive one distinct terminal current sequence for each retained start number."""
import alternate_test as alt
from alternate_test import t,sys,json
import numpy as np

HERE=t.E
LAST=2**32-1
CASES=[(cycle,i)for cycle in (0x55555555,0xAAAAAAAA) for i in range(120)]
CASES.extend((cycle,i)for cycle in (1,2,3,4,0x7fffffff,0x80000000,LAST-1,LAST)for i in (0,7,16,48))
CASES.extend((cycle,i)for cycle in (1,2,3,4)for i in range(1,7))
START_US=12000
SLOT_US=250
ZERO_US=START_US+64*SLOT_US

def levels(cycle):
    if type(cycle)!=int or not 1<=cycle<=LAST:
        raise ValueError('The retained request number is invalid.')
    return tuple(x for i in range(32) for x in ((24,12) if cycle>>i&1 else (12,24)))

def net(cycle,i):
    case=t.specs[i]
    deck=(alt.net if cycle%2==0 else alt.d.dual_net)(case)
    if case[0] in ('stuck_high','no_test'):
        return deck
    times=[]
    previous=0
    for j,level in enumerate((*levels(cycle),0)):
        start=START_US+SLOT_US*j
        times.extend([f'{start}u {previous}',f'{start+20}u {level//12}'])
        previous=level//12
    assert deck.count('7.02m 0)')==1
    return deck.replace('7.02m 0)','7.02m 0 '+' '.join(times)+')')

def span(t0,v,a,end,width):
    mask=(t0>=end-width)&(t0<=end)
    assert mask.sum()>20 and t0[mask][0]<=end-width+2.01 and t0[mask][-1]>=end-2.01
    return dict(end_us=end,span_V=[v[mask].min(),v[mask].max()],
               span_mA=[a[mask].min(),a[mask].max()])

def run(cycle,i):
    body=net(cycle,i)
    sp=t.active.e.simulate.sp
    sp.load(body)
    sp.cmd('save v(main) v(charge) v(pc) i(vproofread) i(lch)')
    sp.cmd('tran 2u 33m 0 2u uic')
    def v(n):return np.asarray(sp.vector(n))
    time=v('time')
    assert abs(time[-1]-.033)<1e-8 and np.diff(time).min()>0,sp.logs[-6:]
    main=v('v(main)')
    volts=v('v(charge)')-main
    ma=v('i(vproofread)')*1000
    us=time*1e6
    def read(end,width):
        return span(us,volts,ma,end,width)
    marks=[read(round(ms*1000),200)for ms in t.TIMES_MS]
    bits=[read(START_US+j*SLOT_US+230,100)for j in range(64)]
    last=read(32850,200)
    return dict(cycle=cycle,case=t.specs[i],index=i,marks=marks,code=bits,off=last,
            peak_V=max(abs(volts)),bank_V=max(abs(main)),choke_A=max(abs(v('i(lch)'))),
            energy_J=float(np.trapezoid(volts*ma*.001,time)),peak_W=max(abs(volts*ma*.001)),
            sha256=t.sha256(body.encode()).hexdigest())

def path(j):
    return HERE/f'tag-{j:03d}.json'

if __name__=='__main__':
    assert __debug__
    j=int(sys.argv[1])
    v=run(*CASES[j])
    raw=json.dumps(v,allow_nan=False,separators=(',',':'))+'\n'
    if sys.argv[2:]==['--save']:path(j).write_text(raw)
    assert path(j).read_text()==raw
    print(j,v['cycle'],v['case'],round(float(v['peak_V']),4),flush=True)
