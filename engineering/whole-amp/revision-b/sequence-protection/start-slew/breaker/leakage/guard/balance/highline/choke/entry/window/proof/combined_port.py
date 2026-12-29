"""Run the resistance proof and the loaded T1 start without clearing the circuit."""
from contextlib import contextmanager
from unittest.mock import patch
from decimal import Decimal
import json,sys
import numpy as np
import request_code as code
import loaded
from terminal_frames import expected,stream,bounds
from counter_guard import Retention,Status

TURN=Decimal('.0335')
E=code.HERE
a=loaded.a

def settings(i):
    # Use every loaded corner. Retain the same 673.2 ohm pair in both phases.
    return 21+i,(i%4)

def shift(line):
    def offset(s):
        return str(Decimal(s)+TURN)
    if ' PWL(' in line:
        label,wave=line.split('PWL(')
        s=wave[:-1].split()
        assert len(s)%2==0 and s[0]=='0'
        for i in range(2,len(s),2):s[i]=offset(s[i])
        return label+'PWL('+' '.join(s)+')'
    if ' PULSE(' in line or ' SIN(' in line:
        label,wave=line.split('(')
        s=wave[:-1].split()
        i=3 if label.endswith('SIN')else 2
        s[i]=offset(s[i])
        return label+'('+' '.join(s)+')'
    if '(time-'in line:return line.replace('(time-',f'(time-{TURN}-')
    assert 'time'not in line.lower() or line.startswith('*'),line
    return line

def circuit(before,deck):
    # Only the original AC and control times change. The test-port sequence
    # runs on absolute time. Keep the existing clock and all detector limits.
    altered='\n'.join(shift(line)for line in deck.split('\n'))
    source=[q for q in before.splitlines()if q.startswith(('Bproof','Vproof'))]
    assert len(source)==4 and altered.count('Vline ')==1
    # Force local time points only at the observation windows. Use a
    # disconnected time marker. The all-run maximum step remains 40 us.
    marker=['0 0']
    for j,(u,_)in enumerate(expected(1)):
        width=100 if 5<=j<69 else 200
        marker.extend([f'{v}.5u {(v//2)%2}' for v in range(u-width-4,u+5,2)])
    source.append('Vlocaltime ticks 0 PWL('+' '.join(marker)+')')
    return altered.replace('\n.end\n','\n'+'\n'.join(source)+'\n.end\n')

@contextmanager
def joined(i):
    before=code.net(*settings(i))
    original=a.adjust
    with patch.object(a,'adjust',lambda v,k:circuit(before,original(v,k))):
        yield

def native(mark):
    # Keep the finite-value and strict input checks at the boundary.
    # Converting only numeric simulator scalars must not admit string input.
    out=dict(end_us=mark['end_us'])
    for k in ('span_V','span_mA'):
        assert all(isinstance(x,(np.floating,float)) and np.isfinite(x)for x in mark[k])
        out[k]=[float(x)for x in mark[k]]
    return out

def readback(i,vec):
    t=np.asarray(vec('time'))
    assert abs(t[-1]-14.0335)<1.e-10 and min(np.diff(t))>0
    end=int(np.searchsorted(t,float(TURN),side='right'))
    def get(x):return np.asarray(vec(x))[:end]
    v=get('v(charge)')-get('v(main)')
    ma=get('i(vproofread)')*1000.
    n,idx=settings(i)
    marks=[native(code.span(t[:end]*1e6,v,ma,u,100 if 5<=j<69 else 200)) for j,(u,_)in enumerate(expected(n))]
    assert max(abs(get('v(line)')))<1e-6
    proof=dict(cycle=n,index=idx,marks=marks[:5],code=marks[5:69],off=marks[-1],
      max_V=float(max(abs(v))),max_A=float(max(abs(get('i(lch)')))),bank_V=float(max(abs(get('v(main)')))),
      J=float(np.trapezoid(v*ma*.001,t[:end])),time_s=float(t[end-1]),
      post_current_A=float(max(abs(np.asarray(vec('i(vproofread)'))[end:]))))
    return end,proof

def authorize(p):
    n=p['cycle']
    s=Status(n)
    g=Retention(n-1,n-1)
    assert g.reserve(n,n,s)
    for pair in stream(p):
        assert g.tick((n,n),s,pair),(n,pair[0])
    assert g.take((n,n),s,True,True,True,33500)
    assert p['post_current_A']<1e-9 and p['max_A']<1e-6 and p['bank_V']<.001
    return bounds(p)['margin_V']
