"""Run selected floating-regulator DC controls. Keep source faults and aging distinct."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import sys
import regulator as dc
import bleed_option as add
from divider import ph,FALSE,save,STORE,BASE

# The construction of R520-R543 leaves two 100 kΩ parts in each of six
# parallel strings per arm. Keep the higher resistance for the load floor.
HEATER=2e5/3.
UP=2e5*1.05/3
DOWN=HEATER*.95
SWEEP=dc.BEFORE['rows']
assert UP==70000 and len(SWEEP)==1440

def select(name,row):
    if name=='all':return True
    if name=='low':return row['profile']=='low'
    if name=='high':return row['profile']=='high'
    if name=='single':
        return row['pass_fault']=='none' and row['detector'].startswith('intact_')
    assert name=='cold'
    return row['cold']and row['profile']=='low'and row['raw_V']==550

def plans():
    severe=dict(down=True,bias=.99,leak=1e-5)
    yield 'current','all',dc.configuration(UP)
    yield 'strong','high',dc.configuration(DOWN)
    yield 'earlier_heater','cold',dc.configuration(dc.OLD)
    yield 'nominal_heater','cold',dc.configuration(HEATER)
    yield 'aged','low',dc.configuration(UP,down=True)
    yield 'graded','cold',dc.configuration(HEATER*1.01,down=True,leak=1e-5)
    yield 'aged_picked','cold',dc.configuration(HEATER*1.03,down=True,pickups=True,leak=1e-5)
    yield 'aged_picked_bias','cold',dc.configuration(HEATER*1.03,pickups=True,**severe)
    yield 'current_bias','cold',dc.configuration(UP,bias=.99,leak=1e-5)
    yield 'aged_bias','cold',dc.configuration(UP,**severe)
    yield 'aged_bias_sense','cold',dc.configuration(UP,pickups=True,**severe)
    yield 'extra_load','low',dc.configuration(UP,bleed=add.MAX_R,**severe)
    yield 'extra_load_sense','cold',dc.configuration(UP,bleed=add.MAX_R,pickups=True,**severe)
    # Lose one whole string after one open. A short leaves one 100 kΩ member
    # of that string. Use intact protection loads and both pass units.
    yield 'heater_open','single',dc.configuration((2e5/5+1e5/3)*1.05)
    yield 'heater_short','single',dc.configuration((2e5/7+1e5/3)*.95)
    # One short in the additional string leaves at least 690 kΩ nominal.
    yield 'extra_short','single',dc.configuration(DOWN,bleed=(add.TOTAL-max(add.VALUES))*.95)

def roots():
    files=[dc.FIXTURE,dc.HD/'detector-contract.json',dc.HD/'series-contract.json',
        dc.HD/'pass-contract.json',dc.HD/'reset-contract.json',dc.SIM/'preamp-low-sense.json',
        BASE/'power/heater_midpoint.py',STORE/'extra-load.json',STORE/'setting.json',
        Path(__file__),*[Path(q.__file__)for q in
           (dc,dc.prior,dc.series,dc.series.p,dc.series.p.sp,dc.rl.old,add)]]
    result={p.name:ph.sha(p)for p in files}
    assert len(files)==len(result)
    return result

def rows(choice):
    return [q for q in SWEEP if select(choice,q)]

def deck_digest(choice,config):
    digest=sha256()
    for q in rows(choice):
        (_,_,_,sha)=dc.build(q,config)
        digest.update(bytes.fromhex(sha))
    return digest.hexdigest()

def study(name,choice,config):
    tests=[]
    digest=sha256()
    for q in rows(choice):
        x=dc.point(q,config)
        digest.update(bytes.fromhex(x['deck']))
        profile=x['parameters']
        x['regulator_W']=x['drop_V']*x['regulator_A']+profile['iadj']*(x['drop_V']+profile['vref'])
        tests.append(x)
    weakest=min(tests,key=lambda q:q['regulator_A'])
    counts=Counter(k for q in tests for k in q['flags'])
    return dict(rows=len(tests),source_subset=choice,config=dict(heater_ohm=config['topology']['heater_divider_ohm'],
        low_Vref=config['profiles']['low']['vref'],gate_factor=config['gate_factor'],
        upward_A=config['upward_leakage'],extra_monitors=config['extra_monitors'],added_ohm=config['extra_bleed']),
        deck_identity=digest.hexdigest(),failures=dict(counts),weakest=weakest,
        max_kcl_A=max(abs(t['kcl_A']) for t in tests),
        min_current_A=weakest['regulator_A'],min_drop_V=min(r['drop_V'] for r in tests),
        max_drop_V=max(r['drop_V']for r in tests),max_power_W=max(r['regulator_W']for r in tests),
        max_current_A=max(r['regulator_A']for r in tests),max_output_V=max(r['output_V']for r in tests),
        max_gate_V=max(r['max_gate_V']for r in tests),over_625mW=sum(r['regulator_W']>.625 for r in tests))

def check(name,d):
    assert d['max_kcl_A']<dc.KCL
    assert d['min_current_A']==d['weakest']['regulator_A']
    assert (d['min_current_A']<dc.LOAD)==('load'in d['failures'])
    print('dc_checks.py',name,d['rows'],round(d['min_current_A']*1000,6),
          d['failures'],round(d['max_power_W'],5),flush=True)

def run(verify):
    path='minimum.json'
    prev=ph.read(STORE/path)if verify else {}
    inputs=roots()
    original=deck_digest('all',dc.BASE)
    print('dc_checks.py historical decks',len(SWEEP),original,flush=True)
    out={}
    for name,choice,config in plans():
        if verify:
            result=prev['groups'][name]
            assert result['rows']==len(rows(choice))
            assert result['deck_identity']==deck_digest(choice,config)
        else:result=study(name,choice,config)
        check(name,result)
        out[name]=result
    doc=dict(**FALSE,inputs=inputs,original_decks=original,control_count=len(SWEEP),
        total=sum(v['rows']for v in out.values()),groups=out,
        minimum_A=dc.LOAD,credit_all_pickups=False)
    assert roots()==inputs
    save(path,doc,verify)
    print('dc_checks.py points',doc['total'])

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    if '--preview'in sys.argv:
        print('dc_checks.py proposed points',sum(len(rows(c))for k,c,base in plans()))
        print(len(roots()),'inputs')
        # Every original deck hash is checked during the full run.
        for row in (SWEEP[0],SWEEP[-1]):dc.build(row,dc.BASE)
        print('Old minimum',dc.target()['regulator_current_A'])
    else:run('--check'in sys.argv)
