"""Recheck the 800 ms comparison. Keep the two muted misses visible."""
import sys,json
from schedule import ALL,OUT,path,gate,check_hash

def compare():
    results={}
    drops=[]
    for tag,cases in ALL.items():
        rows=[]
        for i,case in enumerate(cases):
            r=json.loads(path(tag,i).read_text())
            margin=check_hash(tag,i,r)
            if tag=='full':
                duties=r['observed']['entry']
                assert r['result']['charge_screen'] and r['result']['limits_met']
                assert r['observed']['L1']['peak_A']<.15
                rows.append(dict(case=case,peak_A=r['result']['max_A'],margin_mV=margin,
                                 contacts=duties['contacts']))
                continue
            if tag=='contacts':
                flags=[gate.check(m,s)['always']for m,s in zip(r['gates'],('first','final'))]
                assert all(flags)==(case[-1]!='open')
                rows.append(dict(case=case,peak_A=r['L1_A'],later=flags))
                continue
            if tag=='loss':
                choices=[(r['marks'][-1],'delayed')]
            elif tag=='front':
                choices=list(zip(r['marks'][1:],('delayed','confirm')))
            else:
                assert tag=='start'
                choices=list(zip(r['marks'][1:],('delayed','confirm','first','final')))
            votes=[gate.check(m,s)for m,s in choices]
            must=all(v['always']for v in votes)
            may=all(v['possible']for v in votes)
            peak=r['L1_A'] if tag=='front' else r['peak_A']
            bad=case[-1]!='normal' if tag=='front' else case[3]=='playing_load'
            if bad:
                assert not may
                if tag!='front' or case[-1]!='open':
                    assert not votes[0]['possible']
            elif tag=='loss' and not must:
                assert may and case[4]==10 and votes[0]['margins']['high_V']<0
                drops.append(dict(case=case,limit_V=.95*193,
                    indicated_V=gate.indicated_peak(choices[0][0]['peak_V'],1.)[1]))
            else:
                assert must
                if tag=='front':assert peak<.15
            rows.append(dict(case=case,peak_A=peak,always=must,possible=may))
        results[tag]=rows
    assert sum(map(len,results.values()))==332
    assert len(drops)==2
    return dict(groups=results,muted_misses=drops,recommended=False,hardware=False)


if __name__=='__main__':
    assert __debug__
    result=compare()
    txt=json.dumps(result,allow_nan=False,indent=1)+'\n'
    p=OUT/'comparison.json'
    if sys.argv[1:]==['--save']:p.write_text(txt)
    assert p.read_text()==txt
    print('800 ms. Checked 332. Keep both misses.',result['muted_misses'])
