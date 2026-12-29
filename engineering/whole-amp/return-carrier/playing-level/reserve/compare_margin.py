"""Reconcile AC, averaged and pulsed results with the unmodified reference board."""
from basis import *
import travel
from soak import retune
from grade import former
from fit import BANKS

NAMES=('prior','pulse','joint','limited','span')
STEPS={'pulse':(10,),'joint':(10,5),'prior':(10,5),'limited':(10,5),'span':(10,)}
AVG={'prior':B/'evidence/margin.json','pulse':E/'avg-pulse.json','joint':E/'avg-joint.json',
     'limited':E/'limited-avg-0.json','span':E/'span-avg-0.json'}
TONE={'prior':B/'evidence/limit.json','pulse':E/'tone-pulse.json','joint':E/'tone-joint.json',
      'limited':E/'limited-tone-0.json','span':E/'span-tone-0.json'}
lo,hi=LIMITS['20000']

def check_run(x,tag,case,ns):
    is_control=tag=='prior'
    assert x['label']==('780'+case[0].upper() if is_control else tag+'-'+case)
    assert x['step_ns']==ns and x['case']==case and x['cycles']==list(range(14,19))
    assert x['carrier_kHz']==sw.SIDES[case] and x['pulses']==(339 if case=='heavier' else 382)
    assert x['bank_pF']==BANKS.get(tag,CONTROL)[1] and x['split']==is_control
    assert x.get('reference_index',3)==(2 if case=='heavier' and not is_control else 3)
    assert x['points']>STOP/(ns*1e-9) and abs(x['stop_s']-STOP)<1e-12
    assert x['max_step_s']<=ns*1.0001e-9 and x['area_error_V']<1e-8
    assert len(x['gates_V'])==4 and max(y[1] for y in x['gates_V'].values())<-10
    assert max(x['winding_error_V'])<1e-7 and x['primary_error_V']<1e-7
    assert not x['release'] and not x['hardware_verified']
    m=[min(y-lo,hi-y)for y in x['fund_Vpk']]
    assert len(m)==5 and m==x['margin_V'] and min(m)>=0 and x['passed']

def compare_one(tag):
    ac=read(TONE[tag])
    old=read(TONE['prior'])
    assert len(ac['rows'])==len(old['rows'])==30
    assert ac['prior']==old['prior'] and ac['board']==old['board']
    assert not ac['release'] and not ac['hardware_verified']
    for path,digest in ac['files'].items():assert sha(travel.ROOT/path)==digest,path
    for a,b in zip(ac['rows'],old['rows']):
        assert all(a[k]==b[k] for k in ('case','condition','state','presence_ohm'))
        assert abs(a['fit_Vrms']-sw.TARGET)<1e-6
    comparison={key:max(abs(r['worst'][key]['dB'])for r in ac['rows'])for key in ['5000','10000','20000']}
    assert comparison['5000']<=.50
    av=read(AVG[tag])['rows']
    for a in av:
        assert a['source_Vpk']==1.35 and a['bridge_rail_room_V']>0
        y=a['values']['fx_return']['fund']
        l,h=LIMITS[str(a['Hz'])]
        assert min(y-l,h-y)==a['margin_V']
    assert (min(x['margin_V'] for x in av)<0)==(tag=='pulse')
    output=dict(AC_peak_change_dB=comparison,avg_count=len(av),avg_pass=sum(a['margin_V']>=0 for a in av),tone_count=30)
    for c in CASES:
        a,=[x for x in av if x['Hz']==20000 and x['case']==c]
        if tag=='pulse':trim,raw=deck(board(),c,BANKS[tag])
        else:
            cfg,raw=retune(tag,c)
            trim=cfg['trim_ohm']
        assert a['trim_ohm']==trim
        wave=raw.replace(AC,'Bpedal pedal 0 V=1.35*min(time*20000/2,1)*sin(2*pi*20000*time)')
        assert a['deck']==fingerprint(wave)
        held,=[x for x in ac['rows'] if x['condition']=='held' and x['case']==c and x['state']=='active' and x['presence_ohm']==12500]
        assert abs(held['trim_ohm']-trim)<1e-7
        assert held['deck']==fingerprint(raw)
        pulses=[]
        for ns in STEPS[tag]:
            path=R/f'evidence/780{c[0].upper()}-{ns}.json' if tag=='prior' else E/f'{tag}-{c}-{ns}.json'
            x=read(path)
            check_run(x,tag,c,ns)
            assert x['trim_ohm']==trim
            if tag!='prior':assert x['average_deck']==a['deck']
            if pulses:assert all(x[k]==pulses[0][k]for k in ('analog','cards','receiver','deck'))
            pulses.append(x)
        delta=max(abs(a-b)for a,b in zip(pulses[0]['fund_Vpk'],pulses[-1]['fund_Vpk'])) if len(pulses)==2 else None
        if delta is not None:assert delta<.0002
        v=pulses[-1]
        output[c]=dict(trim_ohm=trim,avg_Vpk=a['values']['fx_return']['fund'],avg_margin_V=a['margin_V'],
                        step_change_V=delta,step_ns=v['step_ns'],pulse_min_V=min(v['margin_V']),pulse_final_Vpk=v['fund_Vpk'][-1])
    return output

def long_checks(results):
    rows={}
    for tag in ('prior','joint','limited','moved'):
        a=read(E/('soak-'+tag+'-lighter-300-720.json'))
        assert a['cycles']==720 and abs(a['stop_s']-.036)<1e-10
        assert a['bridge_room_V']>0 and a['points']>216000 and a['case']=='lighter'
        cfg,raw=retune(tag,'lighter')
        assert a['deck']==fingerprint(raw.replace(AC,'Bpedal pedal 0 V=1.35*min(time*20000/2,1)*sin(2*pi*20000*time)'))
        assert cfg['trim_ohm']==a['trim_ohm'] and cfg['fixed_ohm']==a['fixed_ohm']
        vals=a['levels_Vpk']
        assert a['first']==14 and len(vals)==707
        margins=[min(v-lo,hi-v)for v in vals]
        assert min(margins)==a['minimum_margin_V']
        first=next((i for i,x in enumerate(margins,14) if x<0),None)
        assert first==a['first_outside']
        anchor=vals[4]-results[tag]['lighter']['avg_Vpk'] if tag in results else None
        rows[tag]=dict(at_cycles_Vpk={str(i):vals[i-14]for i in [14,18,180,360,720]},
              step_difference_at_18_V=anchor,margin_V=min(margins),first_miss=first,final_increment_V=vals[-1]-vals[-2])
    return rows

def check_grade():
    record=read(E/'grade-switch.json')
    avg=read(E/'grade-avg.json')
    trim,net=former(board(),'heavier',CONTROL)
    assert record['trim_ohm']==avg['trim_ohm']==trim
    wave=net.replace(AC,'Bpedal pedal 0 V=1.35*min(time*20000/2,1)*sin(2*pi*20000*time)')
    assert avg['deck']==record['average_deck']==fingerprint(wave)
    assert record['cycles']==list(range(14,19)) and record['step_ns']==10
    assert abs(record['stop_s']-STOP)<1.e-10 and record['max_step_s']<1.001e-8
    assert record['pulses']==339 and not record['split']
    margins=[min(y-lo,hi-y)for y in record['fund_Vpk']]
    assert margins==record['margin_V'] and record['passed']==(min(margins)>=0)
    return dict(pulse_min_V=min(margins),average_margin_V=avg['margin_V'])

def run():
    assert read(E/'travel.json')==travel.check()
    summary={}
    for tag in NAMES:
        row=compare_one(tag)
        summary[tag]=row
        print(tag,row['heavier']['pulse_min_V'],row['lighter']['pulse_min_V'],flush=True)
    assert sum(x['tone_count'] for k,x in summary.items() if k!='prior')==120
    for tag in ('span','limited'):
        assert all(summary[tag][c]['pulse_min_V']>summary['prior'][c]['pulse_min_V'] for c in CASES)
    if sys.argv[1]=='--short':return
    wind=long_checks(summary)
    sources=[*HERE_FILES(),*AVG.values(),*TONE.values(),*(p for p in E.glob('*.json') if p.name!='summary.json')]
    sources.extend(R/f'evidence/780{side}-{step}.json'for side in ('H','L')for step in (10,5))
    out=dict(control_and_trials=summary,sustained=wind,legacy_25ppm=check_grade(),
             files={str(p.relative_to(travel.ROOT)):sha(p) for p in sorted(set(sources))},
             release=False,hardware_verified=False,issued_change=False)
    write('summary',out)
    for k,x in wind.items():print(k,x['margin_V'],x['step_difference_at_18_V'],x['first_miss'])
def HERE_FILES():
    return [*D.glob('*.py'),D/'options.csv',R/'solve_k.py',R/'transformer.py',B/'compare.py',B/'strong.py',B/'loaded.py',B/'switching.py']
if __name__=='__main__':
    assert __debug__ and len(sys.argv)==2 and sys.argv[1] in ('--short','--check','--save')
    run()
