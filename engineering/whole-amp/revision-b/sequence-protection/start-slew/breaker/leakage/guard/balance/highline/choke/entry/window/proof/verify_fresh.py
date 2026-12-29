"""Prove the freshness model against both 120-case histories and retain its limitation."""
from fresh_cases import *
def verify():
    results={}
    rows=[data(i)for i in (0,1)]
    guards=Counter()
    old=Counter()
    broken=Counter()
    for p in range(2):
        cycle=11+p
        now=[frame(v,cycle)for v in rows[p]]
        assert len(now)==120
        assert [evaluate(cycle,v)for v in now]==[True]*8+[False]*112
        for v in now[:8]:
            guards.update(negatives(cycle,v,now[8:]))
        for age in (1,2):
            history=[frame(v,cycle-age)for v in rows[(cycle-age-1)%2][:8]]
            for i,real in enumerate(now):
                for prev in history:
                    for mode in ('reused','relabeled','both'):
                        permitted=evaluate(cycle,replay(real,prev,mode))
                        if i<8 and age==2 and mode=='both':
                            assert permitted
                            broken['live_ok_but_false_capture_id']+=1
                            continue
                        assert not permitted,(p,age,i,mode)
                        old[f'{age}_{mode}_'+('ok' if i<8 else 'fault')]+=1
            # Reissue the archived waveform through both direct comparators and
            # ADC inputs. This deliberate common failure is outside the proof.
            for prev in history:
                dual_miss=[tuple((c,replace(w,level=SEQUENCES[p][i]))for c,w in pair)
                           for i,pair in enumerate(prev)]
                blind=replay(dual_miss,prev,'both')
                blind=[tuple((replace(c,conversion=(cycle,i),fresh=replace(c.fresh,epoch=cycle)),w)
                            for c,w in pair) for i,pair in enumerate(blind)]
                assert evaluate(cycle,blind)==(age==2)
                if age==2:broken['both_analog_and_capture_stale']+=1
        results[str(p)]=dict(accepted=8,blocked=112,port_J=max(v['port_J'] for v in rows[p][:8]),
                     port_W=max(v['port_W'] for v in rows[p]),max_V=max(v['max_V'] for v in rows[p]))
    for previous,new in [(None,1),(-1,0),(MAX_CYCLE,0),(14,14),(20,19),(24,26)]:
        g=Gate(previous)
        assert not g.start(new,Status(new))
        guards['retention']+=1
    obj=Gate(5)
    for cycle in range(6,14):
        assert obj.start(cycle,Status(cycle))
        for pair in frame(rows[(cycle-1)%2][0],cycle):
            assert obj.observe(Status(cycle),pair)
        assert obj.finish(Status(cycle),True,True,True,12000)
        assert not obj.start(cycle,Status(cycle))
        guards['reuse']+=1
    return dict(patterns=results,controls=guards,stale=old,uncontained=broken,
        ordinary_replay_rejected=sum(v for k,v in old.items()if '_both_'not in k),
        bad_live_rejected=sum(v for k,v in old.items()if k.endswith('_both_fault')),
        hardware=False,certified=False,release=False)

if __name__=='__main__':
    assert __debug__
    r=verify()
    text=json.dumps(r,indent=1,sort_keys=True,allow_nan=False)+'\n'
    f=E/'freshness.json'
    if sys.argv[1:]==['--save']:f.write_text(text)
    assert f.read_text()==text
    print('guards',sum(r['controls'].values()),'old',r['ordinary_replay_rejected'],
          'bad but relabeled',r['bad_live_rejected'],'limitations',r['uncontained'])
    print(r['patterns'])
