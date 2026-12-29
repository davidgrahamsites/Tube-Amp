"""Rebuild both circuits and classify timing separately from the voltage limit."""
from twin import D,E,build,plans,g,pair,hashlib,json,sys
from seven import settings
from release import cases
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(n):return g.read(E/(n+'.json'))
def record():
    paired=pair.HERE/'evidence/pair.json'
    earlier=g.read(paired)['rows']
    jam,=[r for r in earlier if r['test']=='jam']
    assert jam['peak_V']>300 and jam['channel_off_us']is None
    main=sorted(read('lane-0')+read('lane-1'),key=lambda r:r['index'])
    seven=read('seven')
    release=read('release')
    for records,spec in [(main,plans()),(seven,settings()),(release,cases())]:
        for r,(tag,p) in zip(records,spec,strict=True):
            assert r['group']==tag and p==r['case']
            assert hashlib.sha256(build(p).encode()).hexdigest()==r['sha256']
            assert abs(r['end_s']-p.get('ms',4)*1e-3)<1e-10
            assert r['step_s']<=p.get('ns',100)*1e-9+1e-12 and abs(r['charge_error_C'])<1e-9
            assert r['refresh_peak_A']<=11/47+1e-6
            if tag in ('both_open','forced','force','blind'):
                assert r['channel_us']is None and r['rail_V']>300
            elif tag=='boot':
                assert r['min_bias_V']>5 and r['latch_V']>.95 and r['drive_V']>3
            else:
                assert r['channel_us']is not None and r['rail_V']<297.4 and r['latch_V']<.1
                if p.get('failed') in ('A','B'):
                    bad=0 if p['failed']=='A' else 1
                    assert r['branch_A'][bad]<1e-9 and r['branch_A'][1-bad]>.01
                else:assert min(r['branch_A'])>.01
    assert all(r['drive_V']>5 for r in release)
    assert len(main)==30 and len(seven)==17 and len(release)==2
    assert [i for i,r in enumerate(main+seven) if (r['delay_us'] or 0)>150]==[6,7]
    assert abs(main[28]['delay_us']-main[0]['delay_us'])<.1
    assert abs(main[29]['delay_us']-main[18]['delay_us'])<.1
    assert abs(seven[14]['delay_us']-seven[4]['delay_us'])<.1
    data=main+seven+release
    summary=dict(hardware_verified=False,simulations=len(data),baseline_failure_V=jam['peak_V'],
                 highest_combined_A=max(r['sum_A']for r in data),
                 highest_branch_A=max(max(r['branch_A']) for r in data),
                 highest_resistor_J=max(max(r['pulse_J']) for r in data),
                 max_supply_peak_A=max(r['refresh_peak_A']for r in data),
                 largest_abs_residual_C=max(abs(r['charge_error_C'])for r in data))
    for n in (6,7):
        subset=[r for r in data if r['case']['count']==n]
        weak=[r for r in subset if r['group']=='boot']
        loss=[r for r in subset if r['case'].get('event')=='guard']
        charged=[r for r in subset if r['trip_us'] and r['channel_us']]
        fails=[r for r in subset if not r['channel_us'] and r['group']!='boot']
        assert len(subset)==len(weak)+len(loss)+len(charged)+len(fails)
        delay=max(r['delay_us'] for r in loss)
        low=g.RUN['raw24_fall_V'][0]
        p=121*n/(4700*.95)
        summary[str(n)]=dict(armed=len(weak),min_bias_V=min(r['min_bias_V']for r in weak),
          receiver_W=max(r['receiver_W'] for r in weak),
          bleed_bound_W=p,low_input_V=low,current_at_70_percent_A=p/.7/low,
          spare_input_W=low*.015-p/.7,guard_cases=len(loss),guard_late=sum(r['delay_us']>150 for r in loss),
          longest_guard_us=delay,supervisor_target_us=140-(delay-100),
          charged_cases=len(charged),peak_V=max(r['rail_V']for r in charged),
          longest_after_overdrive_us=max(r['delay_us']for r in charged),failed_openings=len(fails))
    summary['sha256']={str(p.relative_to(D.parents[1])):sha(p) for p in
        [*sorted(D.glob('*.py')),*sorted(f for f in E.glob('*.json') if f.name!='summary.json'),
         paired,pair.HERE/'pair.py',g.HERE/'guard_trial.py']}
    return summary

if __name__=='__main__':
    result=record()
    if sys.argv[1:]==['--record']:
        (E/'summary.json').write_text(json.dumps(result,allow_nan=False,indent=2)+'\n')
    assert read('summary')==result
    print(json.dumps({k:v for k,v in result.items()if k!='sha256'},indent=2))

