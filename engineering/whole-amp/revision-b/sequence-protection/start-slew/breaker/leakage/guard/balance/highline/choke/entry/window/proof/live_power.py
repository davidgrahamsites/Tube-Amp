"""Pause an active ngspice transient. Use only the observed past to release T1."""
from dataclasses import replace
import combined_port as cp
from combined_port import np,expected,stream,native,code,Retention,Status
from hashlib import sha256

PAUSE=33100
ENABLE=33500
EXTRA=' v(arm_a) v(arm_b) v(available) v(pc)'

def interpose(net):
    """Represent two open permits upstream of the T1 primary. No hardware drivers."""
    assert net.count('Vline line 0 SIN')==1
    return net.replace('Vline line 0 SIN',
        'VenableA arm_a 0 0\nVenableB arm_b 0 0\n'
        'Bprimary line 0 V=V(arm_a)*V(arm_b)*V(available)\nVline available 0 SIN')

def capture(n,vec):
    t=np.asarray(vec('time'))
    assert abs(t[-1]-PAUSE*1e-6)<1.e-10 and min(np.diff(t))>0
    v=np.asarray(vec('v(charge)'))-np.asarray(vec('v(main)'))
    ma=np.asarray(vec('i(vproofread)'))*1000.
    marks=[native(code.span(t*1.e6,v,ma,u,100 if 5<=idx<69 else 200))
           for idx,(u,_)in enumerate(expected(n))]
    off=t>=.03265
    def peak(k):return float(np.max(abs(np.asarray(vec(k)))))
    assert peak('v(line)')<1e-6 and peak('v(available)')<1e-6
    assert peak('v(arm_a)')==peak('v(arm_b)')==0.
    return dict(cycle=n,marks=marks[:5],code=marks[5:69],off=marks[-1],
        count=len(t),time_s=float(t[-1]),bank_V=peak('v(main)'),choke_A=peak('i(lch)'),
        current_at_off_mA=float(max(abs(ma[off]))),
        command_off=bool(np.max(abs(np.asarray(vec('v(pc)'))[off]))<1.e-9))

def accept(row,mode='normal',previous=None):
    """Cold-start preconditions are assumed inputs. Never use the expected test outcome."""
    n=row['cycle']
    st=Status(n)
    gate=Retention(n-1,n-1)
    if mode=='history':gate.previous=(n-2,n-1)
    if not gate.reserve(n,n,st):return False
    data=stream(row)
    if mode.startswith('stale'):
        old=stream(previous,n)
        if mode=='stale_all':data=old
        else:
            attr=mode.split('_')[1]
            data=[tuple(replace(x,**{attr:getattr(y,attr)}) for x,y in zip(l,r))
                for l,r in zip(data,old)]
    for i,pair in enumerate(data):
        if mode=='lost_reset'and i==35:st=replace(st,fresh_reset=False)
        if mode=='swapped'and i==11:pair=pair[::-1]
        if mode=='ready_stuck'and i==44:
            pair=(replace(pair[0],buffer=replace(pair[0].buffer,low_ready=False)),pair[1])
        if not gate.tick((n,n),st,pair):return False
    if mode=='reset':gate=Retention(n,n)
    off=(row['command_off'] and row['current_at_off_mA']<.08 and
         row['bank_V']<.001 and row['choke_A']<1.e-6 and mode!='current')
    output=gate.take((n,n),st,mode not in ('cut_A','weld_A'),mode not in ('cut_B','weld_B'),off,
        34001 if mode=='late'else PAUSE)
    assert not gate.take((n,n),st,True,True,True,ENABLE)
    return output

def prefix(t):
    return sha256(t.astype('<f8').tobytes()).hexdigest()

def measure(send,vec,command,n,mode='normal',previous=None):
    send('stop when time >= 33.1m')
    send(command)
    row=capture(n,vec)
    t=np.asarray(vec('time')).copy()
    history=prefix(t)
    fields=('v(main)','v(charge)','i(lch)','i(vproofread)','v(line)')
    stored=[prefix(np.asarray(vec(k)))for k in fields]
    grant=accept(row,mode,previous)
    send('delete all')
    if grant:
        send('alter VenableA = 1')
        send('alter VenableB = 1')
    elif mode in ('weld_A','weld_B'):
        send('alter Venable'+mode[-1]+' = 1')
    send('resume')
    times=np.asarray(vec('time'))
    assert len(times)>len(t) and history==prefix(times[:len(t)])
    assert stored==[prefix(np.asarray(vec(k))[:len(t)])for k in fields]
    assert abs(times[-1]-float(command.split()[2]))<1.e-8
    assert min(np.diff(times))>0
    before=times<=ENABLE*1.e-6
    line=np.asarray(vec('v(line)'))
    available=np.asarray(vec('v(available)'))
    a=np.asarray(vec('v(arm_a)'))
    b=np.asarray(vec('v(arm_b)'))
    assert max(abs(line[before]))<1.e-6 and max(abs(available))>150
    peak=float(max(abs(line)))
    if grant:
        assert peak>150 and max(abs(line-available))<1e-5
        assert a[-1]==b[-1]==1
    else:
        assert peak<1e-6 and a[-1]*b[-1]==0
    return dict(rec=row,mode=mode,granted=grant,initial_hash=history,state_hash=stored,
       last_s=float(times[-1]),line_peak_V=peak,available_V=float(max(abs(available))),
       permits=[float(a[-1]),float(b[-1])],after_count=len(times)-len(t))
