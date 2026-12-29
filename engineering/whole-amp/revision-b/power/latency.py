"""Measure the slow loss of bias-tap charging. Keep the previous short capture as a negative control."""
import sys
import json
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
import numpy as np
import opening as o
from opening import bias


def detect(d,fault,step,end):
    assert fault=='R40 open'
    v=bias.fault_deck(d,fault,None)
    t,w,used=bias.simulate(v,end,step)
    s=np.arange(.6,end,.00025)
    sense=np.interp(s,t,w['bias_out'])
    grid=np.interp(s,t,w['bias_grid'])
    assert max(sense[s<bias.FAULT-.001])<-30.05
    result={}
    for key,edge in (('A',-30.05),('B',-29.95)):
        crossing=np.flatnonzero((s>=bias.FAULT)&(sense>=edge))
        assert crossing.size,(edge,max(sense),max(grid))
        result[key]=float(s[crossing[0]]+.00025)
    last=max(result.values())
    assert last+bias.DELAY<end
    return dict(sha256=bias.fixture_hash(v),step_s=used,commands_s=result,old_capture_would_miss=last>1.22,
       last_old_V=float(np.interp(1.21975,t,w['bias_out'])),observed_grid_at_command_V=float(np.interp(last,t,w['bias_grid'])),
       observed_native_at_command_V=float(np.interp(last,t,w['bias_out'])),monitor_duration_s=end)


def replay(folder,index,full,step=35e-6):
    case=list(bias.cases())[index]
    case.update(step=step)
    src=bias.protected((folder/f"basis-{case['line']}.cir").read_text(),case['uF'])
    d=src if full else o.idle_only(src)
    key=sha256((bias.fixture_hash(d)+str(case)+str(full)+''.join(sha256(Path(path).read_bytes()).hexdigest()
          for path in (__file__,o.__file__,bias.__file__,o.transition.__file__))).encode()).hexdigest()
    path=folder/f'late-{index}-{key[:14]}.json'
    print('detection',index,full,flush=True)
    if path.exists() and (row:=json.loads(path.read_text()))['key']==key:return row
    with patch.object(bias,'fault_deck',lambda d,f,c:o.primary(d,f,c,1.,10.)):
        trip=detect(d,case['fault'],step,1.85)
        print(index,trip,flush=True)
        last=max(trip['commands_s'].values())
        case['end']=max(1.8,round(last+.42,2))
        row=dict(key=key,case=case,full=full,trip=trip,observed=bias.stress(case,d,last))
    path.write_text(json.dumps(row,allow_nan=False)+'\n')
    print('completed',index,row['observed']['end_V']['b_main'],flush=True)
    return row


if __name__=='__main__':
    folder=Path(sys.argv[1])
    for item in sys.argv[2:]:
        mode,i=item.split(':')
        if mode=='other':
            o.analyze(folder,int(i),False)
        else:replay(folder,int(i),mode=='full')
