"""Rebuild the calibrated T05 trial from its recorded settings. Never re-trim a warm case."""
from pathlib import Path
import winding_bins as b
from fitted_thermal import digest,rm,ft,m,read,sha,E


def deck(folder,row):
    q=row['request']
    info=row['calibration']
    assert q['edge']==info['edge'] and q['hz']==info['hz']
    assert q['allowance']==info['allowance']
    assert q['pf']==info['pF']
    assert q['parts']==info['values']
    assert info['high_ohm']==q['high'] and info['low_ohm']==q['low']
    data,base,parts=m.fixture(folder,q['pf'],q['parts'])
    x=q['allowance']
    sign=q['edge']*2-1
    names=ft.joint.NAMES
    point={k:v*(1+sign*x[c]) for k,v,c in zip(names,ft.joint.PARTS,['inductor']*2+['capacitor']*2,strict=True)}
    branch=data['scenario']['adjust']
    assert branch['Lleak']==info['leak_H']
    edge=info['corner']
    cold=base
    for k,value in {**dict(zip(rm.PARTS,edge['before'],strict=True)),**point,**branch,
                    'Rlowcopper':q['low'],'Rhighcopper':q['high']}.items():
        cold=rm.replace(cold,k,value)
    initial=rm.trial.set_gain(cold,info['effective_leg_ohm'],20)
    assert rm.fixture_hash(initial)==info['cold']
    factor=1.+m.K*q['rise']
    end=base
    for k,value in {**dict(zip(rm.PARTS,edge['after'],strict=True)),**point,**branch,
                    'Rlowcopper':q['low']*factor,'Rhighcopper':q['high']*factor}.items():
        end=rm.replace(end,k,value)
    stable=rm.replace(rm.trial.set_gain(end,info['drifted_leg_ohm'],info['bridge_db']),'RLOW2',info['rf_ohm'])
    assert rm.fixture_hash(stable)==row['after']
    instant=rm.trial.change(stable,'VINPUT pedal 0 DC 0 AC 1',rm.trial.signal_source('pedal',q['hz'],1.35))
    assert row['result']['solver']=='default'
    assert rm.fixture_hash(instant)==row['result']['transient_hash']
    return initial,stable,instant


def jobs(folder,groups,bins=(1000,500,0)):
    s=b.f.Session(folder)
    for name in groups:
        for q in b.cases(b.CHECK[name],bins):
            yield s.run(q,load_only=True)


def identity(row):
    q=row['request']
    return '-'.join(str(x)for x in [q['pf'],q['low'],q['edge'],q['hz'],q['steps']])


if __name__=='__main__':
    import sys
    folder=Path(sys.argv[1])
    names=set()
    for r in jobs(folder,sys.argv[2:] or ['screen']):
        deck(folder,r)
        key=identity(r)
        assert key not in names
        names.add(key)
    print('bin_snapshot.py',len(names),'cold, drifted and transient hashes match')
