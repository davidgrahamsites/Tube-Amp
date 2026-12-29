"""Extract the matched capacitor cases and check each case-to-air and case-to-pad sum."""
from pathlib import Path
import json,sys,math
from hashlib import sha256
HERE=Path(__file__).resolve().parent
E=HERE/'evidence'
OUT=E/'cooling.json'
HOT='102-drive-64'
FRACTIONS={'uniform':[.75,.75],'less_C29':[.5,1.],'less_C30':[1.,.5],'full':[1.,1.],'half':[.5,.5]}
PARTS=['C29','C30']
TEST='rated_test_current'
FLAGS=dict(release=False,operation_authorized=False,hardware_verified=False)
def sha(p):return sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())


def read_layout(label,boards):
    f=E/(label+'-reservoir.json')
    g=E/(label+'-reservoir-split.json')
    a,b=read(f),read(g)
    for s in a,b:
        assert all(s[k]==v for k,v in FLAGS.items())
        assert s['layout']==label and s['boards']==boards
        assert sha(HERE/'installed_surface.py')==s['reader']
        assert all(sha(HERE.parent/k)==v for k,v in s['inputs'].items())
    assert a['limit_C']==105. and abs(a['test_uA']-3*math.sqrt(600*56))<1.e-9
    assert (a['n'],a['trials'],b['trials'],a['ceiling_trials'])==(96,15552,77760,23328)
    assert a['direct']==16 and a['direct_difference_K']<1.e-5
    assert len(a['rows'])==len(b['rows'])==96 and b['paths']==FRACTIONS
    refs={r['file']:r for r in a['rows']}
    groups={}
    largest=0.
    for r in b['rows']:
        q=refs[r['file']]
        assert r['stamp']==q['stamp']and (r['signal'],r['mm'],r['mode'])==(q['tag'],q['mm'],q['mode'])
        x=q['inputs']
        for form,cases in r['cases'].items():
            for k,d in cases.items():
                assert abs(sum(d['current_A'])-x['total_A'])<1.e-10
                assert max(d['case_C'])==d['max_C']
                for i in range(2):
                    ripple=d['esr_ohm']*d['current_A'][i]**2
                    leak=x['reference_W'] if form==TEST else x['leak_W'][i]
                    body=d['case_C'][i]
                    watts=(body-x['air_C'])*x['G_W_K']*FRACTIONS[k][i]
                    pad=(body-d['pad_C'][i])/d['lead_K_W'][i]
                    largest=max(largest,abs(watts+pad-leak-ripple),abs(watts-d['air_W'][i]),
                                abs(pad-d['lead_W'][i]),abs(d['heat_W'][i]-leak-ripple))
    assert largest<1.e-9
    for w in b['summary']:
        if w['grid_mm']!=.5:continue
        mode=w['mode']
        sub=[r for r in b['rows']if r['mm']==.5 and r['mode']==mode]
        assert len(sub)==24
        cases={}
        for k,fraction in FRACTIONS.items():
            def peaks(z):return z['cases'][TEST][k]
            hot=max(sub,key=lambda z:peaks(z)['max_C'])
            parts=peaks(hot)
            count=sum(peaks(z)['over']for z in sub)
            flagged=[r['signal']for r in sub if peaks(r)['over']]
            expected=w['by_path'][k]
            assert (count,len(flagged),hot['signal'],parts['max_C'])==(
               expected['over'],expected['loads_over'],expected['peak_tag'],expected['peak_C'])
            cases[k]=dict(over=count,loads=flagged,peak=hot['signal'],details=parts)
        hot,=[r for r in sub if r['signal']==HOT]
        original=refs[hot['file']]
        item,=[g for g in a['groups']if g['mode']==mode and g['step_mm']==.5]
        groups[mode]=dict(paths=cases,paired=item['results'],one_can=w['minimum'],
           half_limits=original['slope']['0.5'],circuit=original['circuit'],source=original['inputs'])
    assert set(groups)=={'target','shielded'}
    return dict(records={x.name:sha(x)for x in (f,g)},boards=boards,groups=groups,balance_W=largest,
        validation_K=a['direct_difference_K'],unequal_lead_check_K=b['maximum_difference_K'])


def build(check):
    peak=E/'installed-peaks.json'
    layout=read(peak)
    assert all(layout[k]==v for k,v in FLAGS.items())
    assert layout['reader']==sha(HERE/'installed_peaks.py')
    data={k:read_layout(k,layout['layouts'][k]['boards'])for k in ('mated','film')}
    for mode in ('target','shielded'):
        a,b=[r['groups'][mode]for r in data.values()]
        for key in ('Vrms','Vmean','total_A','reference_W','G_W_K','air_C'):
            assert a['source'][key]==b['source'][key]
        assert a['circuit']==b['circuit']
    obj=dict(layouts=data,peaks=sha(peak),reader=sha(Path(__file__)),air=FRACTIONS,**FLAGS)
    raw=json.dumps(obj,sort_keys=True,allow_nan=False,indent=1)+'\n'
    if not check:OUT.write_text(raw)
    assert OUT.read_text()==raw
    for key,t in data.items():
        r=t['groups']['shielded']
        print(key,round(r['half_limits']['ceiling_uA'],3),t['balance_W'],
            [round(r['paths'][k]['details']['max_C'],5)for k in FRACTIONS])


if __name__=='__main__':
    assert __debug__
    build('--check'in sys.argv)
