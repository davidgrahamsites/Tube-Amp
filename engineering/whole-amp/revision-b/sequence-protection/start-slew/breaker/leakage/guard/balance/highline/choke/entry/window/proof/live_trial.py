"""Use the run decision before the simulated transformer receives any line voltage."""
import joint_trial as j
from joint_trial import loaded,E,settings,json,sys,patch
from contextlib import contextmanager
from live_power import measure,accept,interpose,cp,EXTRA,PAUSE

def path(i):
    return E/f'live-{i:02d}.json'

@contextmanager
def controlled():
    circuit=cp.circuit
    with patch.object(cp,'circuit',lambda p,deck:interpose(circuit(p,deck))):
        yield

def check(i,row):
    trial=row['conditional']
    pre=trial['rec']
    assert trial['mode']=='normal' and trial['granted'] is accept(pre) is True
    assert trial['line_peak_V']>150 and trial['permits']==[1.,1.]
    assert len(trial['state_hash'])==5
    assert abs(pre['time_s']-PAUSE*1e-6)<1e-9 and abs(trial['last_s']-14.0335)<1e-8
    assert all(pre[k]==row['continuous'][k]for k in ('cycle','code','marks','off'))
    with controlled():return j.check(i,row)

def run(i,attempt):
    sp=j.a.e.simulate.sp
    send,vec=sp.cmd,sp.vector
    result={}
    def execute(command):
        if command.startswith('save i(va)'):command+=EXTRA
        if not command.startswith('tran '):return send(command)
        result.update(measure(send,vec,command,settings(i)[0]))
        assert result['granted']
    with controlled(),patch.object(sp,'cmd',execute):
        row=j.run(i,attempt)
    row['conditional']=result
    return row

if __name__=='__main__':
    assert __debug__
    i=int(sys.argv[1])
    row=run(i,int(sys.argv[2]))
    print('controller',i,check(i,row),row['result']['max_A'],flush=True)
    data=json.dumps(row,allow_nan=False,indent=1)+'\n'
    if sys.argv[3:]==['--save']:path(i).write_text(data)
    assert path(i).read_text()==data
