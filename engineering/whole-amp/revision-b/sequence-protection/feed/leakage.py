"""Find signed output leakage at the 5 mA crossing of the retained cold case."""
from pathlib import Path
from math import floor,ceil
import sys
import screen
from screen import c,dc,point,controls

SPECS={'low':(149700,False),'down':(149700,True),
       'down_minus_one':(148203,True),'gate_low':(c.LOW,True),'gate_nominal':(c.NOM,True)}

def characterize(row,res,drift):
    data={}
    def evaluate(uA):
        if uA not in data:
            profile=dc.configuration(70000,down=drift,leak=uA*1.e-6)
            q=point.evaluate(row,profile,(res,res))
            assert all(a=='regulator'for a in q['flags'])
            data[uA]=dict(leakage_uA=uA,regulator_A=q['regulator_A'],drop_V=q['differential_V'],
                output_V=q['output_V'],kcl_A=q['kcl_A'],deck=q['deck'])
        return data[uA]['regulator_A']
    at_zero=evaluate(0)
    at_ten=evaluate(10)
    assert at_zero>at_ten
    guess=round(10*(at_zero-dc.LOAD)/(at_zero-at_ten))
    lo,hi=guess-4,guess+4
    assert evaluate(lo)>=dc.LOAD>evaluate(hi)
    while hi-lo>1:
        mid=(lo+hi)//2
        if evaluate(mid)>=dc.LOAD:lo=mid
        else:hi=mid
    samples=[data[u]for u in sorted(data)]
    assert all(a['regulator_A']>b['regulator_A']for a,b in zip(samples,samples[1:]))
    return dict(feed_ohm=res,extra_downward_drift=drift,at_zero_A=at_zero,at_ten_uA_A=at_ten,
            last_meeting_uA=lo,first_below_uA=hi,samples=samples)

def run(verify):
    source=screen.sources()
    source[Path(__file__).name]=c.ph.sha(Path(__file__))
    row=dc.target()
    assert row['cold']and row['profile']=='low'and row['raw_V']==550
    assert row['pass_fault']=='q1_short'and row['resistance_ohm']==111000
    rows={key:characterize(row,*params)for key,params in SPECS.items()}
    for k,r in rows.items():
        print('leakage.py',k,round(1000*r['at_ten_uA_A'],5),r['last_meeting_uA'],r['first_below_uA'])
    candidate=rows['gate_low']
    assert candidate['last_meeting_uA']>10 and rows['down_minus_one']['first_below_uA']<0
    result=dict(**c.FALSE,source=source,earlier_condition=row,heater_ohm=70000,minimum_A=dc.LOAD,
        pickups_credited=False,positive_current='Enters regulator output from another source',groups=rows)
    c.write('leakage.json',result,verify)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    run('--check'in sys.argv)
