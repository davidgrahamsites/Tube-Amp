"""Bound an opening transition independently from a bias fault. Replay nonconverged events in a reduced fixture."""
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import sys
import json
import re
import numpy as np
import bias
import transition


def idle_only(d):
    # Retain all HT stages, the two 10.01 megohm input loads, the output feedback and the stiff +/-15 rails.
    # Remove only the low-voltage audio path. Keep both SEND input dividers, both buffers unloaded and wet muted.
    a=d.index('Cloop_901 ')
    b=d.index('Vline line ')
    assert 'Vpos pos15 0 15' in d[a:b] and 'Vneg neg15 0 -15' in d[a:b]
    keep=[]
    for s in d[a:b].splitlines():
        if re.match(r'^(Rloop_(43|90[1-6]|91[3-8])|Cloop_90[56]|Vpos|Vneg) ',s):keep.append(s)
    assert len(keep)==17,len(keep)
    keep.extend(['Vquiet silent 0 0','Cdrive silent dry_node 1.1u','Rquiet dry_node FX_RETURN 2724',
             'Rdrydc FX_RETURN 0 1meg','Vwet OUT_BUF 0 0'])
    return d[:a]+'\n'.join(keep)+'\n'+d[b:]


# Keep exp() below the simulator's high-argument limit. The exponent is
# ln(1e12)/3. Cubing the result preserves the intended log interpolation.
CONTACT='Bprimary line contact I=V(line,contact)*1e-9*exp(9.210340371976184*V(permit)^2*(3-2*V(permit)))^3'


def primary(d,fault,command,edge,break_us):
    s=transition.contact(d,fault,command,edge)
    if command is None:return s
    when=command+bias.DELAY
    stmt='Sprimary line contact permit 0 open_primary'
    assert s.count(stmt)==1
    # Approximate the open interval with smooth log conductance between 1 milliohm and 1 gigohm.
    # Retain ideal isolation and the same start time. Do not use this for arc stress.
    s=s.replace(f'{when+1e-6} 0)',f'{when+break_us*1e-6} 0)')
    assert s.count('Vpermit permit 0 PWL(')==1 and f' {when+break_us*1e-6} 0)' in s
    return s.replace(stmt,CONTACT)


def analyze(folder,index,full=False,step=35e-6,edge=1.,opening=10.):
    x=list(bias.cases())[index]
    x['step']=step
    src=bias.protected((folder/f"basis-{x['line']}.cir").read_text(),x['uF'])
    d=src if full else idle_only(src)
    key=dict(case=x,source=bias.fixture_hash(src),deck=bias.fixture_hash(d),full=full,edge_us=edge,open_us=opening,
        code=[sha256(Path(f).read_bytes()).hexdigest() for f in (__file__,bias.__file__,transition.__file__)])
    file=folder/('opening-'+str(index)+'-'+sha256(json.dumps(key).encode()).hexdigest()[:16]+'.json')
    if file.exists():
        r=json.loads(file.read_text())
        assert r['key']==key
        return r
    print('start',index,x,full,edge,opening,flush=True)
    with patch.object(bias,'fault_deck',lambda d,f,c:primary(d,f,c,edge,opening)):
        trip=bias.detect(d,x['fault'],step)
        assert None not in trip['commands_s'].values()
        print('detect',index,trip['commands_s'],flush=True)
        result=bias.stress(x,d,max(trip['commands_s'].values()))
    row=dict(key=key,case=x,trip=trip,observed=result)
    print('end',index,result['prior_grid_V'],max(t['plate_W']['mean100_max_after'] for t in result['tubes'].values()),result['end_V']['b_main'],flush=True)
    file.write_text(json.dumps(row,allow_nan=False)+'\n')
    return row


if __name__=='__main__':
    folder=Path(sys.argv[1])
    for token in sys.argv[2:]:
        target,i=token.split(':')
        analyze(folder,int(i),target=='full')
