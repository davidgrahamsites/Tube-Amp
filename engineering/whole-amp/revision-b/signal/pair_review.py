"""Compare the failed 20 kHz endpoints and the two retuned populations against fixed limits."""
from pathlib import Path
from math import isclose, sqrt
import argparse
import json
import winding_pair as trial
from winding_pair import E,ft,rm,center,sha256


def read(p):return json.loads(p.read_text())
def sha(p):return sha256(Path(p).read_bytes()).hexdigest()


def summarize(data):
    failed=read(E/'loose-match.json')['rows']
    masks={}
    seen=set()
    for item in data:
        pf=item['extra_pF']
        profile=trial.POPULATIONS[pf]
        assert [list(k) for k in profile]==item['pF'] and not item['release']
        old,=[k for k in failed if k['high_pF']==pf]
        leak=old['leak_H']
        assert item['sha256']==sha(trial.__file__)
        edge=item['edge']
        nominal=list(rm.VALUES)
        nominal[5:7]=[sum(z)*1.e-12 for z in profile]
        masks.setdefault(pf,dict(fitted_pF=[sum(z) for z in profile],leak_H=leak,tests=[]))
        tests=masks[pf]['tests']
        assert len(item['rows'])==4 and edge in (0,1)
        for r,(hz,n) in zip(item['rows'],[(20000,1200),(20000,2400),(1000,1200),(20,1200)],strict=True):
            k=pf,edge,hz,n
            assert k not in seen
            seen.add(k)
            v=r['result']
            assert r['plan']=='tight' and r['direction']==('low','high')[edge]
            assert r['hz']==hz and v['steps']==n and r['bridge_db']==(19.9,20.1)[edge]
            assert r['inputs']['Lleak']==leak and abs(r['fitted_Vrms']-rm.TARGET)<5e-5
            assert 110.6<r['trim_ohm']<4359.4 and r['leg_ohm']==r['trim_ohm']+5760
            sn=2*edge-1
            assert r['RF_ohm']==rm.RF*(1+ft.THIN*sn)
            assert r['RG_ohm']==rm.FIXED*(1-ft.THIN*sn)+r['trim_ohm']*(1-ft.TRACK*sn)
            low,high=rm.LIMITS[str(hz)]
            f=v['JR1']['fundamental_Vpk']
            assert isclose(f,sqrt(2)*v['coherent']['fundamental_rms'],rel_tol=1.e-8)
            assert v['window_Vpk']==[low,high]
            margin=min(f-low,high-f)
            assert isclose(margin,v['signed_margin_V'],abs_tol=1.e-8)
            assert r['analytical_combinations']==524288
            initial=r['corner']['before']
            for j in [5,6]:
                assert nominal[j]*.9975-1.e-22<=initial[j]<=nominal[j]*1.0025+3.e-12+1.e-22
                assert abs(r['corner']['after'][j]-initial[j])<=nominal[j]*ft.CERAMIC+1.e-22
            tests.append(dict(hz=hz,side=r['direction'],n=n,peak_V=f,margin_V=margin,
                inside=margin>=0,last_cycle_V=v['JR1']['last_cycle_change_V'],
                harmonics_pct=v['JR1']['harmonics_2to10_percent']))
        assert item['rows'][0]['after_hash']==item['rows'][1]['after_hash']
        assert item['rows'][0]['leg_ohm']==item['rows'][1]['leg_ohm']
        delta=abs(tests[-4]['peak_V']-tests[-3]['peak_V'])
        masks[pf]['largest_step_delta_V']=max(masks[pf].get('largest_step_delta_V',0),delta)
        masks[pf]['previous_fail_V']=min(q['result']['signed_margin_V'] for q in old['cases'] if q['result']['steps']==2400)
        assert masks[pf]['previous_fail_V']<0
    assert len(seen)==16
    deps=[Path(z.__file__) for z in (trial,ft,center,center.joint,center.joint.ol,rm)]
    deps.extend([Path(__file__),E/'loose-match.json',E/'joint-lc-32.json',E/'joint-lc-33.json'])
    return dict(release=False,hardware_verified=False,automatic_selection=False,
        scope='Two fixed winding models. Selected timing and LC parts. Average bridge and held wet load. No automatic identification. The source is 1.35 V peak. Each endpoint has one gain adjustment before drift.',
        sha256={k.name:sha(k)for k in deps},populations=masks,runs=data)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--collect',type=Path)
    opts=p.parse_args()
    dest=E/'retuned-pairs.json'
    data=[read(opts.collect/f'pair-{x}-{sum(v[0])}-{sum(v[1])}-{k}.json') for x,v in trial.POPULATIONS.items()
          for k in (0,1)] if opts.collect else read(dest)['runs']
    report=summarize(data)
    raw=json.dumps(report,indent=1,allow_nan=False)+'\n'
    if opts.collect:dest.write_text(raw)
    assert dest.read_text()==raw
    for pf,g in report['populations'].items():
        print(pf,'pF',g['fitted_pF'],sum(t['inside'] for t in g['tests']),'of 8 passed. Minimum margin',min(t['margin_V'] for t in g['tests']),'V')
    # Reject a repeated endpoint and a substitution for the other winding.
    for broken in ([data[0]]+data[:-1],[dict(data[0],pF=data[-1]['pF'])]+data[1:]):
        try:summarize(broken)
        except AssertionError:pass
        else:raise ValueError('Bad comparison accepted')


if __name__=='__main__':main()
