"""Insert the separate load reading into the low-level T05 model. No frequency sweep is requested from hardware."""
from pathlib import Path
from cmath import phase
from math import degrees
from unittest.mock import patch
import json
import sys
from hashlib import sha256
import loose_options as ac
import loose_observations as obs


def sha(p):return sha256(p.read_bytes()).hexdigest()


def sample(leak,pf,nf,load,high,low):
    x={}
    with patch.object(ac.loose,'RLO',low),patch.object(ac.loose,'RHI',high):
        decks=[]
        for switch in [False,True]:
            deck=ac.circuit(leak,pf,switch)
            assert deck.count('Rfixture p b 50k')==1 and deck.count('Cfixture p b 2.7n')==1
            deck=deck.replace('Rfixture p b 50k','Rfixture p b %.12g'%load)
            deck=deck.replace('Cfixture p b 2.7n','Cfixture p b %.12gn'%nf)
            decks.append(deck)
        a,b=map(ac.solve,decks)
        for hz in ac.FREQ:
            expected=ac.by_hand(hz,leak,pf,load=load,nf=nf)[3]
            ratio=b[hz][1]/a[hz][0]
            assert abs(expected-ratio)<1.e-8,(hz,ratio,expected)
            x[hz]=dict(gain=abs(ratio),phase_model_deg=degrees(phase(ratio)),
                  calculated_output_mV_at_100mV=100.*abs(ratio),complex_error=abs(expected-ratio))
    return dict(model_shunt_pF=pf,model_leak_H=leak,model_load_ohm=load,
        fixture_nF=nf,high_trial_ohm=high,low_trial_ohm=low,points=x,
        deck_hashes=[sha256(row.encode()).hexdigest() for row in decks])


def compute():
    ledger=json.loads(obs.LEDGER.read_text())
    reported=obs.result({q['id']:q for q in ledger['events']})
    data=reported['bench']
    load=data['parallel_kohm']*1000.
    low=reported['calculation']['low_ohm']
    high=[*data['p1_ohm'],data['p2_ohm']]
    ref=ac.E/'loose-match.json'
    matches=json.loads(ref.read_text())['rows']
    values={q['high_pF']:q['leak_H'] for q in matches}
    assert set(values)=={0,500,1000} and not reported['release']
    c4=data['capacitor_trials'][3]
    now_nf,alt_nf=c4['raw_nF'][0],c4['if_additive_nF'][0]
    levels=sorted({2.565,2.7,2.835}|{v for obsrow in data['capacitor_trials'] for field in ('raw_nF','if_additive_nF') for v in obsrow[field]})
    assert levels==[2.56,2.565,2.57,2.58,2.59,2.7,2.835]
    rows=[]
    for pf,leak in sorted(values.items()):
        for high_r in high:
            for nf in levels:
                rows.append(sample(leak,pf,nf,load,high_r,low))
            rows.append(sample(leak,pf,2.7,50000.,high_r,low))
    summary={}
    for hz in ac.FREQ:
        def band(fn):
            ys=[r['points'][hz]['gain'] for r in rows if fn(r)]
            return [min(ys),max(ys)]
        now=lambda r:r['model_load_ohm']==load
        summary[hz]=dict(
             c4_indication=band(lambda r:now(r) and r['fixture_nF']==now_nf),
             c4_if_additive=band(lambda r:now(r) and r['fixture_nF']==alt_nf),
             samples={str(v):band(lambda r:now(r) and r['fixture_nF']==v) for v in levels},
             indicated_R_indicated_C=band(lambda r:now(r) and r['fixture_nF']==data['capacitance_nf']),
             indicated_R_nominal_C=band(lambda r:now(r) and r['fixture_nF']==2.7),
             indicated_R_5pct_C=band(lambda r:now(r) and 2.565<=r['fixture_nF']<=2.835),reference_R_nominal_C=band(lambda r:not now(r)))
    files=[ref,obs.OUT,Path(ac.__file__),Path(ac.loose.__file__),Path(__file__)]
    return dict(readings=reported['bench'],results=summary,cases=rows,inputs={p.name:sha(p) for p in files},
         scope='Uncorrected high readings, contact-corrected low estimate, 50 ohm generator, matched 10 megohm and 20 pF tips. Assumed 100 mH. Capacitor indications 2.57–2.59 nF, conditional empty-socket subtraction and 2.7 nF ±5%. Model only.',
         hardware_verified=False,winding_selection=None,measured_gain=None,release=False)


if __name__=='__main__':
    obs.main()
    result=compute()
    target=ac.E/'loose-loaded-comparison.json'
    extra=target.with_suffix('.js')
    subset=dict(results=result['results'],inputs=result['inputs'],load_kohm=result['readings']['parallel_kohm'],hardware_verified=False,measured_gain=None)
    js='window.MATR0206_COMPARISON='+json.dumps(subset,indent=1,allow_nan=False)+';\n'
    if '--write' in sys.argv:
        extra.write_text(js)
        target.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    else:
        old=json.loads(target.read_text())
        assert old['measured_gain'] is None and old['winding_selection'] is None and old['release'] is False
        compare=json.loads(extra.read_text().split('=',1)[1].strip()[:-1])
        assert compare['results']==old['results'] and compare['inputs']==old['inputs']
        assert compare['load_kohm']==old['readings']['parallel_kohm'] and compare['measured_gain'] is None and not compare['hardware_verified']
        assert len(old['cases'])==len(result['cases'])==72
        assert old['inputs']==result['inputs']
        for row,limits in result['results'].items():
            for kind,band in limits.items():
                old_band=compare['results'][str(row)][kind]
                if isinstance(band,dict):
                    assert set(band)==set(old_band)
                    for key in band:
                        assert max(abs(x-y) for x,y in zip(old_band[key],band[key],strict=True))<1.e-8
                else:assert max(abs(x-y) for x,y in zip(old_band,band,strict=True))<1.e-8
        for m,n in zip(old['cases'],result['cases'],strict=True):
            for f in ac.FREQ:
                assert abs(m['points'][str(f)]['gain']-n['points'][f]['gain'])<1.e-8
    print('loose_loaded',len(result['cases']),[(k,x['c4_indication'],x['c4_if_additive']) for k,x in result['results'].items()])
