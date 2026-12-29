"""Bind saved AC, averaged and switched results to source data and design. No live I/O."""
import sys,json,itertools
from circuit import ROOT,E,PARENT,k,np,net
from recipes import get,OPTIONS
from correlate import summary,SWEEP,RAMP

def load(path):
    return json.loads(path.read_text())


def verify(partial=False):
    fit=summary()
    assert fit==load(E/'fit.json')
    span=load(E/'travel.json')
    assert len(span['rows'])==24
    assert span['source']==k.sha(k.WHOLE/'revision-b/evidence/wiper-range.json')
    keys={(row['label'],row['case'],row['bridge_dB'],row['ground_error']) for row in span['rows']}
    assert keys==set(itertools.product(('lower','center','upper'),k.ENDPOINTS,(19,21),(-.0025,.0025)))
    for row in span['rows']:
        assert row['small_stop_Vrms']>k.TARGET>row['large_stop_Vrms']
        assert row['passed'] and min(row['low_clearance_ohm'],row['high_clearance_ohm'])>0
        assert abs(row['fit_Vrms']-k.TARGET)<1e-6
    bands=[]
    large=[]
    ac={}
    burst_decks={}
    for label in OPTIONS:
        path=E/(label+'-ac.json')
        if partial and not path.exists(): continue
        data=load(path)
        p,cf,cg=get(label)
        assert np.allclose(data['p'],p,rtol=1e-9) and (cf,cg)==(data['cf'],data['cg'])
        assert data['points_Hz']==list(k.POINTS) and data['grid_count']==1399
        rows=data['rows']
        assert len(rows)==24 and data['band_points']==493
        assert {(r['case'],r['stage'],r['mode'],r['presence_ohm']) for r in rows}==set(
            itertools.product(k.ENDPOINTS,('fit','held'),k.STATES,k.PRESENCE))
        for case in k.ENDPOINTS:
            t,={r['trim_ohm'] for r in rows if r['case']==case}
            assert min(t-110.6,4359.4-t)>0
            for stage in ('fit','held'):
                raw=net(p,case,stage,t,cg,cf)
                for r in rows:
                    if r['case']!=case or r['stage']!=stage: continue
                    d=k.variant(raw,r['presence_ohm'],r['mode'])
                    assert k.fingerprint(d)==r['deck']
                    assert (abs(r['worst_dB'])<=.5)==r['pass_band'] and r['label']==label
                    assert 80<=r['worst_Hz']<=5000
                    if r['mode']=='active' and r['presence_ohm']==12500:
                        if stage=='fit': assert abs(r['JR1_1k_Vrms']-k.TARGET)<1e-6
                        else: ac[label,case]=r['deck']
            extra=label in ('lower','center','upper')
            path=E/(label+'-'+case+('-edge' if extra else '')+'.json')
            if partial and not path.exists(): continue
            a=load(path)
            assert not a['hardware_verified'] and not a['release'] and a['case']==case
            if extra:
                assert a['net']==ac[label,case]
                tests=[a['simulation']]
            else:
                assert a['deck']==ac[label,case] and a['trim_ohm']==t
                tests=a['rows']
                assert len(tests)==3
            for test in tests:
                hz,amp=test['Hz'],test['source_Vpk']
                assert test['bridge_rail_room_V']>0
                tone=f'Bpedal pedal 0 V={amp}*min(time*{hz}/2,1)*sin(2*pi*{hz}*time)'
                fixture=k.variant(raw,12500,'active')
                assert k.fingerprint(fixture.replace(k.AC,tone))==test['deck']
                if hz==20000 and amp==1.35: burst_decks[label,case]=test['deck']
                if amp!=1.35:
                    assert hz==1000 and amp==.1 and test['margin_V'] is None
                    continue
                v=test.get('values',test)['fx_return']['fund']
                lo,hi=k.LIMITS[str(hz)]
                margin=min(v-lo,hi-v)
                assert abs(margin-test['margin_V'])<1e-9 and [lo,hi]==test['limits']
                large.append(dict(label=label,case=case,hz=hz,peak_V=v,margin_V=margin,
                                  passed=margin>=0,source=path.name))
        worst=max(rows,key=lambda r:abs(r['worst_dB']))
        bands.append(dict(label=label,pass_count=sum(r['pass_band'] for r in rows),
                          worst_dB=worst['worst_dB'],frequency_Hz=worst['worst_Hz'],
                          table='evidence/'+label+'-ac.json'))
    pulses=[]
    for path in sorted(E.glob('*.json')):
        if '-pulse' not in path.name and 'ns-r' not in path.name: continue
        a=load(path)
        if path.name.endswith('.stop.json'):
            assert not a['complete'] and 'Timestep too small' in a['diagnostic']
            continue
        label,case=a['label'].split('-')
        if partial and (label,case) not in burst_decks: continue
        assert a['average_deck']==burst_decks[label,case] and not a['split']
        assert not a['hardware_verified'] and not a['release']
        assert a['cycles']==list(range(14,19)) and len(a['fund_Vpk'])==5
        assert max(a['winding_error_V'])<1e-7 and abs(a['stop_s']-.0009)<1e-12
        lo,hi=k.LIMITS['20000']
        gaps=[min(v-lo,hi-v) for v in a['fund_Vpk']]
        assert np.allclose(gaps,a['margin_V']) and a['passed']==(min(gaps)>=0)
        pulses.append(dict(label=label,case=case,carrier_kHz=a['carrier_kHz'],
                           minimum_V=min(gaps),pass_count=sum(x>=0 for x in gaps),source=path.name))
    if not partial:
        assert len(bands)==7 and len(large)==22
        assert {q['case'] for q in pulses if q['label']=='center'}==set(k.ENDPOINTS)
    playing=[]
    anchor=k.SIM/'mable-playing-rating.json'
    vjack=load(anchor)['runs'][0]['last_four_100ms'][-1]['fundamental_Vpk']['jack_tip']
    for case in k.ENDPOINTS:
        path=E/f'center-{case}-playing.json'
        if partial and not path.exists():continue
        doc=load(path)
        assert doc['deck']==ac['center',case] and doc['source']==k.sha(anchor)
        assert [row['source_Vpk'] for row in doc['rows']]==[1.35,vjack,.1]
        for r in doc['rows']:
            a=r['values']
            assert r['Hz']==1000 and r['steps']==600
            if r['source_Vpk']==1.35:
                lo,hi=k.LIMITS['1000']
                x=a['fx_return']['fund']
                assert abs(r['margin_V']-min(x-lo,hi-x))<1e-9
            assert r['bridge_rail_room_V']>0
            playing.append(dict(source=r['source_Vpk'],case=case,tip=a['tip']['fund'],
                             winding_Vrms=a['port']['fund']/2**.5,mixer_Vrms=a['fx_return']['fund']/2**.5,
                             winding_input_Vrms=a['wind']['fund']/2**.5,margin_V=r['margin_V']))
    if not partial:
        assert len(playing)==6
    files=[SWEEP,RAMP,anchor,k.MAIN,k.REVERB,k.bind.OUT,PARENT/'evidence/original.json',PARENT/'reserve/fit.py',
           PARENT/'recovery/solve_k.py',PARENT/'recovery/transformer.py',PARENT/'recovery/fixture_k.py',
           *[PARENT/(f+'.py') for f in ('strong','bench','loaded','switching')],
           *sorted(ROOT.glob('*.py')),*sorted(x for x in E.glob('*.json') if x.name!='summary.json')]
    hashes={str(x.relative_to(k.WHOLE.parent)):k.sha(x) for x in files}
    return dict(sha256=hashes,hardware_verified=False,release=False,bands=bands,bursts=large,pulses=pulses,playing=playing,
                stops=[p.name for p in sorted(E.glob('*.stop.json'))],
                travel=[min(r['wiper_ohm'] for r in span['rows']),max(r['wiper_ohm'] for r in span['rows'])])


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--save'],['--check'],['--progress'])
    doc=verify(sys.argv[1]=='--progress')
    out=E/'summary.json'
    if sys.argv[1]=='--save': out.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
    if sys.argv[1]!='--progress': assert load(out)==doc
    print('audio',sum(r['pass_count'] for r in doc['bands']),len(doc['bands'])*24,
          'travel',doc['travel'],'strong',sum(r['passed'] for r in doc['bursts']),len(doc['bursts']))
    for r in doc['bursts']:
        if r['hz']==20000: print(r['label'],r['case'],round(r['peak_V'],4),round(r['margin_V'],5))
    print('switching',doc['pulses'],'numerical stops',doc['stops'])
