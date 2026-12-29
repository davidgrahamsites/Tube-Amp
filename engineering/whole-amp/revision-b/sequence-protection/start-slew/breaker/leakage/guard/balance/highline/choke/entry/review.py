"""Reconstruct and score the unmodified L1 sweep and the 400 ms controls."""
from hashlib import sha256
import json
import entry_trial as e
import check_contacts as contact
import early_gate as gate
import front_study as front
import restart_study as restart
import restore_times as off
import fixed

def read(p):
    return json.loads(p.read_bytes())

def checksum(row,net):
    assert row['sha256']==sha256(net.encode()).hexdigest()

def full():
    rows=[]
    for key,spec in e.test.models():
        a=read(e.test.E/(key+'.json'))
        b=read(e.HERE/(key+'.json'))
        margin=e.test.check(a,spec)
        trial=e.verify(b,spec)
        x=a['observed']['L1']
        y=b['observed']['L1']
        assert x['peak_A']>.15>y['peak_A']
        assert x['excursions']==1 and y['excursions']==0
        rows.append(dict(key=key,case=spec,original=x,added=y,original_margin_mV=margin,
                         added_margin_mV=trial,contacts=b['observed']['entry']['contacts']))
    assert len(rows)==20
    return rows

def earlier():
    out=[]
    for i,spec in enumerate(contact.cases()):
        r=read(contact.key(i))
        assert tuple(r['case'])==spec
        checksum(r,contact.make(*spec))
        decisions=[gate.check(m,k)['always'] for m,k in zip(r['gates'],('first','final'))]
        assert all(decisions)==(spec[-1]!='open')
        if spec[-1]=='open':
            assert r['duty']['contacts'][0] is None and r['duty']['peak_K0_A']==0
        if spec[-1]=='weld':
            assert r['duty']['contacts'][0] is None and r['duty']['peak_K0_A']>0
        out.append(dict(case=spec,peak=r['L1_A'],stages=decisions))
    return out


def measure_front():
    rows=[]
    for i,case in enumerate(front.cases()):
        r=read(front.key(i))
        assert tuple(r['case'])==case
        checksum(r,front.build(case))
        a,b,c=r['marks']
        early=gate.check(a,'entry')
        first=gate.check(b,'entry')
        seen=gate.check(c,'confirm')
        if case[-1]=='normal':
            assert first['always'] and seen['always'] and not early['possible']
            assert r['L1_A']<.15
            for m,s in [(b,'entry'),(c,'confirm')]:
                assert not gate.check(m,s,sensor=.5)['possible']
                assert not gate.check(m,s,current_scale=.5)['possible']
        else:
            assert not (first['possible'] and seen['possible'])
        rows.append(dict(case=case,peak=r['L1_A'],entry=first['possible'],check=seen['possible']))
    return rows

def restart_cases():
    model=restart.clamp.read_model(restart.DEFAULT)
    baseline=[]
    for i,case in enumerate(restart.cases()):
        row=read(restart.key(i))
        assert tuple(row['case'])==case
        checksum(row,restart.build(case,model)[0])
        a,b,c,d,f=row['marks']
        trend=gate.trend(a,b)
        decisions=[gate.check(m,s) for m,s in zip((b,c,d,f),('entry','confirm','first','final'))]
        if case[3]=='playing_load':
            assert not trend['possible'] and not decisions[2]['possible']
        else:
            assert trend['always'] and all(v['always'] for v in decisions)
        baseline.append(dict(case=case,peak=row['peak_A'],trend=trend['possible'],
                             contacts=row['duty']['contacts'],initial=decisions[0]['possible']))
    delays=[]
    for i,case in enumerate(off.cases()):
        r=read(off.key(i))
        assert tuple(r['case'])==case
        checksum(r,off.net(case,model)[0])
        a,b=r['marks'][0],r['marks'][-1]
        g=gate.check(b,'entry')
        trend=gate.trend(a,b)
        delays.append(dict(case=case,possible=g['possible'] and trend['possible'],
                           always=g['always'] and trend['always'],before_V=r['start_V']))
    assert sum(r['possible']for r in delays if r['case'][3]=='playing_load')==18
    assert sum(not r['possible']for r in delays if r['case'][3]=='muted_idle')==8
    return baseline,delays

def fixed_trials():
    result=[]
    model=restart.clamp.read_model(restart.DEFAULT)
    for i,case in enumerate(fixed.cases()):
        profile,ohm,a,b=case
        r=read(fixed.key(i))
        assert tuple(r['case'])==profile and (r['resistance'],r['first'],r['last'])==(ohm,a,b)
        checksum(r,restart.build(profile,model,False,ohm,a,b)[0])
        v=r['marks'][3]['peak_V']
        hi=gate.indicated_peak(v,1.)[1]
        result.append(dict(case=case,volts=v,worst=hi,inside=hi<=.95*120.))
    assert not any(x['inside']for x in result if x['case'][1]>=1200.)
    return result


def results():
    loads,delay=restart_cases()
    return dict(full=full(),contact=earlier(),front=measure_front(),restart=loads,
                loss=delay,fixed=fixed_trials(),qualified=False)


if __name__=='__main__':
    assert __debug__
    import sys
    out=results()
    text=json.dumps(out,indent=1,allow_nan=False)+'\n'
    file=e.HERE/'control.json'
    if sys.argv[1:]==['--save']:file.write_text(text)
    assert file.read_text()==text
    print({k:len(v)for k,v in out.items()if isinstance(v,list)})
