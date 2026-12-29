"""One execution and verification path for all fault fixtures."""
import hashlib,json,sys
from unittest.mock import patch
import circuit,limits,guard_link,overlap
from circuit import E,deck
from testfeed import cases,trials,execute,choices,ok
from extra import sweep,ramp
from steady import plan,fixture
from run_range import jobs,protected

GROUPS={
    'overlap':(overlap.probes,1,protected),
    'linked':(guard_link.link_cases,1,guard_link.loss),
    'full':(cases,2,deck),
    'controls':(trials,1,deck),
    'profiles':(sweep,1,ramp),
    'run':(plan,3,fixture),
    'limits':(limits.limit_plan,2,fixture),
    'combined':(jobs,4,protected),
}
def path(label,n):
    return E/(f'{label}.json' if label in ('profiles','overlap') else f'{label}-{n}.json')
def run_set(label,n,save=False):
    source,lanes,build=GROUPS[label]
    assert 0<=n<lanes
    seq=list(source())
    out=[]
    with patch.object(circuit,'deck',build):
        for j in range(n,len(seq),lanes):
            row=execute(seq[j])
            print(j,row['group'],row['i'],ok(row),row['feed_us'],row['worst_uA'],len(row['errors']),flush=True)
            out.append(row)
    target=path(label,n)
    if save:target.write_text(json.dumps(out,allow_nan=False,indent=1)+'\n')
    assert out==json.loads(target.read_text())
def records(label):
    source,lanes,build=GROUPS[label]
    data=[json.loads(path(label,i).read_text())for i in range(lanes)]
    out=[]
    for j,(i,g,p) in enumerate(source()):
        r=data[j%lanes][j//lanes]
        assert (i,g)==(r['i'],r['group'])
        choice=list(choices(p))[len(r['errors'])]
        assert r['p']==choice,(label,j,choice,r['p'])
        assert r['hash']==hashlib.sha256(build(choice).encode()).hexdigest(),(label,j)
        assert r['held']>.95 and r['min_gate']>8 and r['before_V']>8 and r['gate_max']<13
        assert abs(r['first_V']-p['v'])<.001 and r['initial']>p.get('bus',550)-5
        assert r['samples']>1000 and r['step_s']<=choice.get('step',100)*1.001e-9
        assert abs(r['end_s']-.0006)<1e-10 and abs(r['error_C'])<1e-9
        assert r['worst_uA']==max(abs(r['min_uA']),abs(r['max_uA']))
        out.append(r)
    assert len(out)==sum(map(len,data))
    return out
if __name__=='__main__':
    assert __debug__
    run_set(sys.argv[1],int(sys.argv[2]),'--save' in sys.argv)
