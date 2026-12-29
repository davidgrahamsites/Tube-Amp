"""Verify the retained physical-bank SPICE results, including the uncorrected counterexamples."""
from pathlib import Path
import sys,json
import common
from common import b,read,sha,HERE
E=HERE/'evidence'

RAW=['fine:raw:1:20000:2400:18','cover:raw:1:20000:2400:18']
LOCAL=[f'{k}:local:{i}:20000:2400:18' for i in (1,2) for k in ('fine','cover')]
FIXED=['heavier:1:20000:1200:18','lighter:2:20000:1200:18']
LONG=[k.replace('1200:18','600:720') for k in FIXED]
GROUPS={'initial':(RAW,FIXED),'pilot':(RAW+LOCAL,FIXED),'held':(RAW+LOCAL,FIXED+LONG)}


def summarize(work,group):
    inputs,doc,data=common.identify(work)
    raw,test=GROUPS[group]
    results=[]
    for key in raw+test:
        pilot=key in raw
        f=work/('t05-boardsim' if pilot else 't05-common')/(key.replace(':','-')+'.json')
        x=read(f)
        assert not x['hardware_verified'] and not x['release'] and not x['operation_authorized']
        assert x['case']==key and x['source' if pilot else 'inputs']==(b.STAMP if pilot else inputs)
        req=x['request']
        q=x['pcb']
        assert req['hz']==20000 and req['pf']==1000 and req['low']==.7 and req['Cg_pF']==784.
        assert q['branches_pF']==doc['branches_pF'][q['model']]
        fit=x['fit']
        assert abs(fit['initial_Vrms']-b.rm.TARGET)<1.e-6
        assert fit['transient']==x['fixture'] and 110.6<fit['trim_ohm']<4359.4
        assert x['cycles']==int(key.split(':')[-1]) and req['steps']==int(key.split(':')[-2])
        base=read(work/'grade-set'/f"g{1+req['side']:02}-20000.json")
        if not pilot:
            assert q['offset_pF']==data['table'][0]['adjustment_pF']
        for j in range(2):
            for state in ('before','after'):
                delta=fit['corner'][state][5+j]-base['fit']['corner'][state][5+j]
                assert abs(delta*1.e12-q['offset_pF'][j])<1.e-8
        if q['strategy']=='raw':
            assert q['offset_pF']==[0.,0.]
        if q['strategy']=='local':
            assert q['offset_pF']==doc['fit'][0]['comparisons'][q['model']]['local_adjust_pF']
        r=x['result']
        common.check_result(r,20000,x['cycles'])
        results.append(dict(key=key,sha256=sha(f),fixture=x['fixture'],model=q['model'],strategy=q['strategy'],
              banks_pF=[q['Cf_bank_pF'],q['Cg_bank_pF']],cycles=x['cycles'],steps=req['steps'],member=req['side']+1,
              calibrated_Vrms=fit['initial_Vrms'],trim_ohm=fit['trim_ohm'],limits_V=r['limits_V'],levels=r['levels'],
              checked=r['checked_cycles'],minimum=r['minimum'],peak_error_W=max(abs(v['error_W'])for v in r['loads'])))
    assert all(x['minimum']['margin_V']<0 for x in results[:2])
    if group=='held':
        for row in results[-2:]:
            ref,=[x for x in results if x['key'] in FIXED and x['member']==row['member']]
            assert ref['fixture']==row['fixture'] and ref['trim_ohm']==row['trim_ohm']
            row['step_delta_V']=row['levels'][0]['peak_V']-ref['levels'][0]['peak_V']
    return dict(group=group,code=sha(Path(__file__)),inputs=inputs,cases=results,
           hardware_verified=False,operation_authorized=False,release=False)


if __name__=='__main__':
    assert __debug__
    group=sys.argv[2]
    target=E/(group+'.json')
    doc=summarize(Path(sys.argv[1]),group)
    if '--check' not in sys.argv:
        target.write_text(json.dumps(doc,allow_nan=False,indent=1)+'\n')
    assert read(target)==doc
    for row in doc['cases']:
        print('trials.py',row['key'],row['minimum']['margin_V'],row['minimum']['cycle'])
