"""Design calculations and immutable evidence checks. No hardware or release authority."""
from pins import ROOT, K, WHOLE, digest
import csv, sys, json, math
from pathlib import Path
E=ROOT/'evidence'
S=ROOT.parent/'playing-level/sample-fit/evidence'
REV=WHOLE/'revision-b/evidence'
def audit():
    hashes={}
    def load(path):
        hashes[str(path.resolve().relative_to(WHOLE.parent.parent))]=digest(path)
        return json.loads(path.read_text())
    pins=load(E/'pins.json')
    assert pins['script']==digest(ROOT/'pins.py')
    pin_counts={k:len(v['pins']) for k,v in pins['native'].items()}
    assert pin_counts==dict(Main=42,Reverb=9,Power=3,Driver=97)
    seal=load(K/'evidence/seal.json')
    assert seal['revision']=='T05-K' and seal['hold']
    for name,h in seal['files'].items():assert digest(K/'board'/name)==h,name
    assert load(K/'evidence/electrical.json')['erc']==0
    fit=load(S/'summary.json')
    assert not fit['hardware_verified'] and not fit['release']
    assert sum(row['pass_count'] for row in fit['bands'])==168
    assert len(fit['bursts'])==22 and sum(row['passed'] for row in fit['bursts'])==19
    assert 110.6 < min(fit['travel']) < max(fit['travel']) < 4359.4
    travel=load(S/'travel.json')['rows']
    assert len(travel)==24 and all(r['passed'] for r in travel)
    chosen=[r for r in fit['bursts'] if r['label']=='center']
    assert len(chosen)==2 and {r['hz'] for r in chosen}=={20000}
    for case in ('heavier','lighter'):
        test=load(S/f'center-{case}-playing.json')['rows'][0]
        v=test['values']['fx_return']['fund']
        assert test['Hz']==1000 and test['source_Vpk']==1.35
        lo,hi=test['limits']
        assert abs(test['margin_V']-min(v-lo,hi-v))<1e-8
        chosen.append(dict(case=case,hz=1000,peak_V=v,passed=lo<=v<=hi))
    assert len(chosen)==4 and all(r['passed'] for r in chosen)
    pulses=[r for r in fit['pulses'] if r['label']=='center']
    assert sum(r['pass_count'] for r in pulses)==10 and min(r['minimum_V'] for r in pulses)>.16
    ac=load(S/'center-ac.json')
    assert (ac['cf'],ac['cg'])==(1198,744) and ac['points_Hz']==[80,1000,5000,10000,20000]
    assert len(ac['rows'])==24 and all(r['pass_band'] for r in ac['rows'])
    band=[]
    for i,f in enumerate(ac['points_Hz']):
        col=[r['sample_dB'][i] for r in ac['rows']]
        band.append(dict(Hz=f,low=min(col),high=max(col)))
    checks=load(ROOT.parent/'feedback-response/evidence/pairs.json')
    checks=[r for r in checks['rows'] if r['R220_ohm']==267]
    assert len(checks)==32 and all(r['loops'][j]['passed'] for j in 'AB' for r in checks)
    margins={j:min(r['loops'][j]['minimum_phase_deg'] for r in checks) for j in 'AB'}
    supply=load(WHOLE/'revision-b-layout/carrier-feed/evidence/active-feed.json')
    rails={p['header']:p for p in supply['supply']['points'] if p['after_J1102_ohm']==.75 and p['drop_V']==.25}
    assert set(rails)=={'normal','joint'}
    for r in rails.values():
        assert r['all_met'] and abs(r['J1102_V']-.098600421*.75-.25-r['VP_V'])<1.e-6
    boot=load(WHOLE/'simulation/return-timer-startup.json')
    short=load(WHOLE/'simulation/return-revised-playing-faults.json')
    assert boot['POL']==1 and boot['verified_launches']==24
    assert short['passed']==short['verified']==len(short['comparisons'])==16
    residual=max(r['peak_V'] for r in short['comparisons'])
    assert residual<short['residual_limit_V']==1
    phase=load(REV/'phase.json')
    assert phase['selected']['meets'] and phase['power']['total_A']<phase['power']['load_limit_A']
    assert phase['startup']['held_ARM_cannot_start_after_recovery']
    witness=load(REV/'mute.json')
    assert witness['summary']['normal 2.16']['passed']==24
    for fault in ('open 2.16','fail_hold 2.16','normal 0.0'):
        assert witness['summary'][fault]['passed']==0
    vt,amps,watts=[],[],[]
    traces=[]
    for case in ['heavier','lighter']:
        record=load(E/f'transition-{case}.json')
        assert record['code']==digest(ROOT/'transition.py') and abs(record['elapsed_s']-.015)<1e-11
        assert record['bridge_room_V']>0 and not record['hardware_verified']
        initial,burst,resume=[record['cycles_Vpk'][s]['fx_return'] for s in ('4','8','13')]
        assert 127.462<burst<137.212 and abs(20*math.log10(resume/initial)-record['return_dB'])<1e-9
        assert abs(record['return_dB'])<.5 and record['muted_peak_V']<1
        assert min(record['tail_peak_A'].values())>max(record['pre_peak_A'])*100
        traces.append([initial,burst,resume,record['return_dB'],record['muted_peak_V'],min(record['tail_peak_A'].values())])
        for hz in (1000,20000):
            stress=load(E/f'stress-{case}-{hz}.json')
            assert stress['source']==digest(ROOT/'stress.py')
            source=load(S/f'center-{case}-playing.json')['rows'][0] if hz==1000 else load(S/f'center-{case}-edge.json')['simulation']
            assert source['deck']==stress['deck']
            actual=next(r for r in chosen if r['case']==case and r['hz']==hz)
            assert abs(actual['peak_V']-stress['JR1_fund_Vpk'])<.002
            for name,part in stress['parts'].items():
                assert part['peak_V'] <400
                assert part['cycle_A_rms'] < {'L920':.37,'L921':.22}[name]
                assert part['peak_A'] < {'L920':.38,'L921':.26}[name]
                vt.append(part['peak_V'])
                amps.append(part['cycle_A_rms'])
            watts.append(stress['series_W'])
    return dict(pin_counts=pin_counts,band_dB=band,loops_deg=margins,TR_timing_us=phase['selected']['latest_us'],
                residual_V=residual,trace=traces,series_W=max(watts),choke_peak_V=max(vt),choke_rms_A=max(amps),
                sources=hashes,hardware_verified=False,fabrication=False,order=False)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--save'],['--check'])
    d=audit()
    p=E/'checks.json'
    if sys.argv[1]=='--save':p.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')
    else:assert d==json.loads(p.read_text())
    print({name:value for name,value in d.items() if name!='sources'})

