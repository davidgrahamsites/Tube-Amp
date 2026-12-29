"""Bind old 10 µH playback to the same two-cycle return meter used for the 6.5 µH comparison."""
from pathlib import Path
import sys
import json
import carrier_record as source
from carrier_record import jobs as job,sha,E,read
from carrier_jobs import snap,cm,rm

OUT=E/'carrier-audio.json'


def verify(row,rec):
    q=row['request']
    w=row['result']
    assert rec['case']==snap.identity(row)
    assert rec['hz']==q['hz'] and rec['steps']==q['steps']
    assert rec['variant'] in job.VARIANTS and rec['choke_ohm_each']==job.VARIANTS[rec['variant']]
    assert min(rec['peak_V']-w['limits_V'][0],w['limits_V'][1]-rec['peak_V'])==rec['margin_V']
    load=source.load_case(rec)
    for c in rec['cycles']:
        assert c['intervals']>=q['steps']-1
        assert 0<c['limits_V'][0]<c['limits_V'][1]<15
        for side,label in (('P','positive'),('N','negative')):
            rr=c['rms_A'][label]**2
            for key,r in [('switch',cm.SWITCH),('choke',rec['choke_ohm_each'])]:
                assert abs(c['losses_W'][key+'_'+side]-rr*r)<1.e-10
        for key in ('high','low'):
            assert abs(c['losses_W'][key]-w['winding'][key]['ohm']*c['rms_A'][key]**2)<1.e-10
    for k,x in [('choke_pair_W',('choke_P','choke_N')),('switch_pair_W',('switch_P','switch_N')),
                ('winding_W',('low','high'))]:
        load[k]=max(sum(c['losses_W'][field]for field in x)for c in rec['cycles'])
    if rec['variant']=='reference':
        assert rec['deck']==w['transient_hash']
        assert max(rec['profile_difference'].values())<2.e-5
    return dict(**load,voltage_Vpk=rec['peak_V'],variant=rec['variant'],hz=q['hz'],steps=q['steps'])


def gather(root,rebuild=False):
    cache=job.Cache(root)
    table=[]
    for row in snap.jobs(root,['screen','fine','audio']):
        w=row['request']
        variants=job.VARIANTS if w['hz']==20000 and w['steps']==1200 else ['reference']
        if rebuild:initial=snap.deck(root,row)[-1]
        for kind in variants:
            rec=cache.query(row,kind,True)
            if rebuild:
                test=initial
                if kind!='reference':
                    for side in ('p','n'):test=rm.replace(test,'Rbridge'+side,cm.SWITCH+job.VARIANTS[kind])
                assert rm.fixture_hash(test)==rec['deck']
            table.append(dict(summary=verify(row,rec),data=rec))
    assert len(table)==108 and len({(q['data']['case'],q['data']['variant'])for q in table})==108
    return table


def assemble(root,rebuild):
    rows=gather(root,rebuild)
    check=read(source.PILOT)
    assert check['record']in [r['data']for r in rows]
    groups={}
    for stage in ['screen','warm','typical','full']:
        kind='reference' if stage in ('screen','full') else stage
        chosen=[i['summary']for i in rows if i['data']['variant']==kind and
                ((i['data']['hz'],i['data']['steps'])==(20000,1200))==(stage!='full')]
        assert len(chosen)==(54 if stage=='full'else 18)
        b=source.budget_cases(chosen)
        for s in b['scenarios']:
            def current(q):
                return s['pvcc_A']+s['analog_and_protection_A']+q['filter_A']+(q['demand_W']+s['unmodeled_W'])/s['rail_V']
            assert abs(max(map(current,chosen))-s['peak']['A'])<1.e-10
            s['over_by_step']={str(m):sum(current(x)>b['available_A']+m*.001 for x in chosen)for m in (0,30,35)}
            assert s['over_by_step']['0']==s['over']
        extremes={k:max(q[k]for q in chosen)for k in ('rms_leg_A','error_W','peak_A','switch_pair_W','winding_W','choke_pair_W','demand_W')}
        misses=[q['name']for q in chosen if q['margin_V']<0]
        groups[stage]=dict(cases=len(chosen),outside=misses,highest=extremes,
            minimum_V=min(q['margin_V']for q in chosen),budget=b)
        print('carrier_matrix.py',stage,len(chosen),len(misses),extremes['demand_W'],flush=True)
    assert all(q['data']['machine'] in ('arm64','x86_64')for q in rows)
    return dict(records=rows,groups=groups,release=False,hardware_verified=False,
                inputs={**job.params(),Path(__file__).name:sha(Path(__file__)),source.PILOT.name:sha(source.PILOT),
                        'carrier_record.py':sha(Path(source.__file__))},
                method='Use 10 uH in both legs. Repeat both cycle power meters. Keep the resistance changes in the first 20 kHz set separate from the 54 fixed-resistance endpoints. Compare the modeled return branch at three budget voltages only.')


if __name__=='__main__':
    record=assemble(Path(sys.argv[1]),'--decks'in sys.argv)
    if '--check'in sys.argv:assert record==read(OUT)
    else:OUT.write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')
