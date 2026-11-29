"""Check the CB-138 bridge, U4 feed and centre-tap wiring across etch and harness trials."""
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from math import sqrt
from bridge_trace_drop import COPPER,simulate_feed
from main_audio_load import RESULTS,rectifier_jobs

ACTUAL=COPPER.with_name('rectifier-feed-copper.json')
SCENARIOS=((35,.005,0),(55,.005,0),(70,.005,0),(70,.010,0),(70,.005,.005),(55,.003,.003),(70,.003,.003))

def sample(args):
    job,foil,lead,ac=args
    r=simulate_feed(job,ACTUAL,foil,lead,lead,ac)
    dissipation={}
    for ref,value in [('R801',5.6),('R802',1.6)]:
        dissipation[ref]=max(v['U4_input_A']**2*value*(1+v['tolerance']) for v in r['rows'])
    return dict(deck=r['deck'],mains_V=r['mains_V'],curve=r['curve'],load=r['load'],
                positive_min_V=r['positive_V']['min'],positive_max_V=r['positive_V']['max'],
                negative_min_V=r['negative_V']['min'],negative_max_V=r['negative_V']['max'],
                U4_input_min_V=min(v['separate_U5_trial']['U4_input_min_V'] for v in r['rows']),
                resistor_W=dissipation,winding_rms_A=r['winding_rms_A'],kcl_error_A=r['kcl_error_A'])

def qualify_midpoint(report):
    network=json.loads(ACTUAL.read_text())
    for s in report['scenarios']:
        r=.01724*(1+.00393*80)*network['feed_pair_length_mm']/(network['feed_pair_width_mm']*s['foil_um'])
        # Stored peak R802 power includes the positive tolerance. Using the
        # smallest such resistance bounds current above both tolerance cases.
        def drop(row):
            return r*sqrt(row['resistor_W']['R802']/(1.6*1.05))
        s['midpoint_ohm']=r
        s['U4_after_midpoint_min_V']=min(row['U4_input_min_V']-drop(row) for row in s['rows'])
        s['U4_midpoint_max_drop_V']=max(map(drop,s['rows']))
        s['low_voltage_after_midpoint_pass']=s['raw_and_U4_low_voltage_pass'] and s['U4_after_midpoint_min_V']>=13
    return report

def main():
    jobs=rectifier_jobs()
    scenarios=[]
    with ProcessPoolExecutor(max_workers=3) as workers:
        for foil,lead,ac in SCENARIOS:
            rows=list(workers.map(sample,[(j,foil,lead,ac) for j in jobs]))
            assert len(rows)==36 and max(r['kcl_error_A'] for r in rows)<1e-5
            minima={n:min(r[n] for r in rows) for n in ('positive_min_V','negative_min_V','U4_input_min_V')}
            maxima={n:max(r[n] for r in rows) for n in ('positive_max_V','negative_max_V','winding_rms_A')}
            low_ok=all(minima[k]>=limit for k,limit in [('positive_min_V',16),('negative_min_V',17.5),('U4_input_min_V',13)])
            other_ok=maxima['positive_max_V']<=27 and maxima['negative_max_V']<=30 and maxima['winding_rms_A']<=1.67
            scenarios.append(dict(foil_um=foil,each_raw_feeder_ohm=lead,centre_tap_ohm=lead,each_winding_lead_ohm=ac,
                     minima=minima,maxima=maxima,raw_and_U4_low_voltage_pass=low_ok,
                     upper_voltage_and_winding_pass=other_ok,
                     peak_resistor_W={k:max(r['resistor_W'][k] for r in rows) for k in ('R801','R802')},rows=rows))
    assert [s['raw_and_U4_low_voltage_pass'] for s in scenarios[:3]]==[False,True,True]
    report=dict(checkpoint='CB-138',copper_model_sha256=hashlib.sha256(ACTUAL.read_bytes()).hexdigest(),
                scope='Two antiphase windings; centre tap returned to the reservoir midpoint through the stated resistance. Voltage sensed at the bank. Actual core, connector/contact resistance, reservoir harness and separate downstream feed remain unmeasured.',
                source_voltage_targets_V={'positive':[16,27],'negative_magnitude':[17.5,30],'U4_min':13},scenarios=scenarios)
    (RESULTS/'loaded-bridge-feed.json').write_text(json.dumps(qualify_midpoint(report),indent=2)+'\n')
    for s in scenarios:print(s['foil_um'],s['each_raw_feeder_ohm'],s['minima'],s['upper_voltage_and_winding_pass'])

if __name__=='__main__':
    main()
