"""Start, block or interrupt T1 on the original loaded circuit. Stop at 66 ms."""
from itertools import product
from live_power import *
from live_trial import loaded,E,json,sys
from terminal_frames import path as prior_file, CASES as prior_cases

LINES=(108,132,198,242)
RECORD=('stale_all','stale_buffer','stale_direct','ready_stuck','history',
        'swapped','lost_reset','current','cut_A','cut_B','reset','late','weld_A','weld_B')
CASES=[(242 if code.t.specs[i][1]<0 else 132,n,i,'normal')
       for n in (0x55555555,0xAAAAAAAA)for i in range(120)]
CASES.extend(product(LINES,(3,4),(0,),RECORD))
COMMAND='tran 40u .066 0 40u uic'
def old(n,mode):
    if not mode.startswith('stale'):return None
    return json.loads(prior_file(prior_cases.index((n-2,0))).read_bytes())

def circuit(line,n,i,mode):
    fault,c,gain,leak=code.t.specs[i]
    before=code.net(n,i)
    a=loaded.a
    with loaded.loaded(),a.revise('fixed',line):
        raw=a.e.entry(a.e.test.expected(line,6.8 if c<0 else 9.2,
                      65.4925 if c<0 else 88.6075),when=1.106)
    deck=cp.circuit(before,raw)
    changes='Rstartup Rlead Rstage0 Rproof_A Rproof_B Rproof_off Cproof_total'.split()
    if fault.startswith(('weld','early')):
        changes.append(('Vlead','Vstage0','Vallow')[int(fault[-1])])
    for label in changes:
        previous,=[r for r in deck.splitlines()if r.startswith(label+' ')]
        altered,=[r for r in before.splitlines()if r.startswith(label+' ')]
        deck=deck.replace(previous+'\n',altered+'\n')
    return interpose(deck)

def run(idx):
    args=CASES[idx]
    line,n,i,mode=args
    net=circuit(*args)
    sp=loaded.a.e.simulate.sp
    sp.load(net)
    sp.cmd('save i(vproofread) v(charge) v(main) i(lch) v(line)'+EXTRA)
    trial=measure(sp.cmd,sp.vector,COMMAND,n,mode,old(n,mode))
    return dict(index=idx,case=list(args),network=sha256(net.encode()).hexdigest(),
      command=COMMAND,trial=trial,bank=float(max(abs(np.array(sp.vector('v(main)'))))),
      choke=float(max(abs(np.array(sp.vector('i(lch)'))))))

def check(idx,row):
    line,n,i,mode=CASES[idx]
    trial=row['trial']
    assert row['index']==idx and row['case']==[line,n,i,mode] and row['command']==COMMAND
    assert row['network']==sha256(circuit(*CASES[idx]).encode()).hexdigest()
    assert trial['mode']==mode and trial['rec']['cycle']==n
    state=accept(trial['rec'],mode,old(n,mode))
    assert state is trial['granted'] is (mode=='normal'and i<8)
    assert abs(trial['last_s']-.066)<1.e-10 and trial['available_V']>150
    assert len(trial['state_hash'])==5
    if state:
        assert trial['line_peak_V']>150 and row['bank']>10
    else:
        assert trial['line_peak_V']<1.e-6
    return state

def path(idx):
    return E/f'switch-{idx:03d}.json'
if __name__=='__main__':
    assert __debug__
    idx=int(sys.argv[1])
    row=run(idx)
    print(idx,row['case'],check(idx,row),row['bank'],row['choke'],flush=True)
    s=json.dumps(row,allow_nan=False,separators=(',',':'))+'\n'
    if sys.argv[2:]==['--save']:path(idx).write_text(s)
    assert path(idx).read_text()==s
