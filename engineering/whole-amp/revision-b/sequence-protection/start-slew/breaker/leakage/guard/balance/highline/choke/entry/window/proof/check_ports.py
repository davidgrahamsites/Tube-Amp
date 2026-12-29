"""Recreate both pre-start test matrices. Save decisions independently of the solver."""
import paired_port as dual
import test_port as t
from proof_bounds import test
from proof_trade import limits,supply
from proof_challenge import run
import json,sys

def review(paired):
    good=[]
    rejected=[]
    ok=[]
    no=[]
    files=dual.path if paired else t.path
    net=dual.dual_net if paired else t.net
    for i,case in enumerate(t.specs):
        row=json.loads(files(i).read_bytes())
        assert tuple(row['case'])==case
        deck=net(case)
        assert t.sha256(deck.encode()).hexdigest()==row['sha256']
        assert row['step_s']==(2.e-6 if paired else 5.e-6)
        assert [l.split()[-1]for l in deck.splitlines() if l.startswith('Vline ')]==['0']
        assert row['bank_V']<.001 and row['choke_A']<1.e-6
        s=test(row['marks'],paired=paired)
        if case[0]=='normal':
            assert s['always'] and s['possible']
            for stuck in (0.,.5):
                assert not test(row['marks'],stuck,paired)['possible']
            good.append(row)
            ok.append([i,s['margin_V'],s['margin_mA']])
        else:
            assert not s['possible'] and not s['always']
            rejected.append(row)
            no.append([i,max(-x['possible_margin']for x in s['read_V']),
                       max(-x['possible_margin']for x in s['read_mA'])])
    assert len(good)==8 and len(rejected)==112
    assert min(m[1] for m in no)>0
    def worst(items):
        return {k:max(m[k]for m in items) for k in
                ('max_V','bank_V','choke_A','port_W','port_J')}
    return dict(accepted=ok,blocked=no,min_margin_V=min(m[1]for m in ok),
                min_miss_V=min(m[1]for m in no),all_max=worst(good+rejected),
                normal_max=worst(good),trial=run(good,rejected)if paired else None)

def result():
    return dict(one=review(False),two=review(True),bounds=limits(),supply=supply(),
                issued=False,hardware=False,approval=False)

if __name__=='__main__':
    assert __debug__
    v=result()
    target=t.E/'port-review.json'
    data=json.dumps(v,sort_keys=True,allow_nan=False,indent=1)+'\n'
    if sys.argv[1:]==['--save']:target.write_text(data)
    assert target.read_text()==data
    for side in ('one','two'):
        u=v[side]
        print(side,len(u['accepted']),len(u['blocked']),u['min_margin_V'],u['min_miss_V'],
              u['all_max'],u['normal_max'])
    print(v['two']['trial']['negative_checks'])
