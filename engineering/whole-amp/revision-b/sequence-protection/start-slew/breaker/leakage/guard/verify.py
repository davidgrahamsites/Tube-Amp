"""Check circuit identity and fault scores independently of the printed report."""
from pathlib import Path
import hashlib,json,sys
from batches import records,GROUPS
from circuit import HERE, E
from testfeed import ok,failures
import warm,limits501

def metrics(rows):
    kept=[r for r in rows if ok(r)]
    return dict(tested=len(rows),passed=len(kept),
        rejected=[(i,r['group'],r['i']) for i,r in enumerate(rows) if not ok(r)],
        last_us=max((r['feed_us'] for r in kept),default=None),
        peak_uA=max((r['worst_uA'] for r in kept),default=None),
        lowest_V=min(r['lowest_V']for r in rows),peak_V=max(r['peak_V'] for r in rows))
def group(rows,kind):
    return [r for r in rows if r['group']==kind]
def startup(p):
    x=json.loads(p.read_text())
    assert x['case']['end']==14 and x['samples']>2e5
    assert x['trial_sha256']==x['net_sha256'] and x['max_port_KCL_A']<2e-6
    assert x['limits_met'] and x['charge_screen'] and 267<x['pre_end_V']<268
    assert min(x[k] for k in ('third_held_V','held_V','normal_permit_V'))>.99
    assert x['edge_max_V']<.33 and x['third_sense_V']<1 and x['run_sense']['9']<.64
    assert x['config']['hot'] and x['config']['tau']==23 and x['config']['edge']==.33
    return {k:x[k]for k in ('config','pre_end_V','third_sense_V','edge_max_V','run_sense','peak_clean','main_loss','peak_to_ground_V')}
def fingerprint(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()
def check():
    sets={k:records(k)for k in GROUPS}
    initial=sets['full']
    before=sets['profiles']
    revised=sets['combined']
    assert list(map(len,(initial,before,revised)))==[145,16,235]
    assert all(map(ok,initial+revised[:161]))
    assert sum(map(ok,before))==7 and sum(map(ok,sets['overlap']))==4
    assert [i for i,r in enumerate(revised)if not ok(r)]==[208]
    assert all(not ok(r)for r in group(sets['controls'],'remove'))
    assert all(ok(r)for r in group(sets['controls'],'device')+group(sets['controls'],'refine'))
    assert all(ok(r)for r in sets['linked'][:24]) and all(not ok(r)for r in sets['linked'][24:])
    old=[json.loads((HERE.parent/'evidence'/f'final-{n}.json').read_text())for n in range(2)]
    assert [j for j in range(145)if not ok(old[j%2][j//2])]==list(failures)
    for j in range(145):
        a=old[j%2][j//2]['p']
        for r in (initial[j],revised[j]):
            for k,v in a.items():
                if k not in ('solver','step'):assert r['p'][k]==v
    cold={f'{v}-{r}':startup(E/f'cold-{v}-{r}.json')for v in (108,132,198,242) for r in (60,75)}
    transfer={str(v):startup(E/f'transfer-{v}-60.json') for v in (108,132)}
    reports={k:metrics(rows) for k,rows in sets.items()}
    reports.update(original=metrics(revised[:145]),six=metrics([revised[i]for i in failures]),
                   loaded=metrics(revised[145:161]),link_good=metrics(sets['linked'][:24]),
                   steps=metrics(group(revised,'floor')),hot=metrics(group(revised,'active_device')))
    delays={str(d):metrics([r for r in group(revised,'isolated') if r['p']['delay']==d])for d in (.7,1,10,20,60)}
    cap=100e-12*550+2*100e-12*20
    charge=limits501.charge(150)
    extra=charge['live_fault_V']+(cap+75e-6*150e-6)/45e-6
    assert extra<300
    files=list(HERE.glob('*.py'))+[f for f in E.glob('*.json')if f.name!='summary.json']
    files+=list(HERE.parent.glob('*.py'))+[HERE.parent/'evidence'/f'final-{n}.json' for n in range(2)]
    return dict(hardware_approved=False,measured=False,groups=reports,delays=delays,
        count=sum(len(r)for r in sets.values()),starts=cold,transfer=transfer,
        cold_charge=charge,extra_rail_estimate_V=extra,warm=warm.calculate(HERE),
        sha256={str(f.relative_to(HERE.parent)):fingerprint(f) for f in sorted(files)})
if __name__=='__main__':
    assert __debug__
    result=check()
    dest=E/'summary.json'
    s=json.dumps(result,allow_nan=False,indent=1)+'\n'
    if sys.argv[1:]==['--save']:dest.write_text(s)
    assert s==dest.read_text()
    print(result['count'],'short tests,',len(result['starts']),'starts,',len(result['transfer']),'transfers')
    for name,x in result['groups'].items():print(name,x['passed'],x['tested'],x['last_us'],x['peak_uA'])
