"""Summarize the J4 alternatives without converting model results into playback permission."""
from hashlib import sha256
import json
from pathlib import Path
from math import isclose

E=Path(__file__).resolve().parents[1]/'evidence'
FILES=('jack','long-jack','jack-preset','jack-extended','jack-load','jack-interlock','jack-drive')


def main():
    data={name:json.loads((E/(name+'.json')).read_text()) for name in FILES}
    def select(name,**conditions):
        return [x for x in data[name]['rows'] if all(x[k]==v for k,v in conditions.items())]
    def values(rows,name):
        return [r['data'][name] for r in rows]
    def peak(rows,stage):
        return max(abs(d['signed_V']) for d in values(rows,stage))
    def fixed(mode):
        (r,)=select('jack',event='insert',dc_mV_or_burst_mV=10,mode=mode,step=.25)
        return r['ranges']['all']['speaker_V']
    baseline=fixed('both receivers')
    held=fixed('hold receivers')
    assert baseline>20 and held<.01
    late=select('long-jack',delay_us=600000,held_at_start=True,ramp_us=1000,step_us=1)
    assert late and max(r['after']['speaker_V'] for r in late)>.8
    previous=select('jack-preset')
    def preset(r):
        (x,)=[v for v in previous if v['key']['dc_mV']==10 and v['key']['resistance_ohm']==r
               and v['key']['step_us']==.5]
        return abs(x['data']['release']['signed_V'])
    assert preset(0)>15 and .28<preset(330)<.32
    extended=select('jack-extended')
    assert len(extended)==17
    load=select('jack-load')
    assert len(load)==31 and all('incomplete' not in x['data'] for x in load)
    steps=[x for x in load if x['spec']['event']=='insert']
    spread=[x for x in steps if x['spec']['load_scale']!=1]
    injection=[x for x in steps if x['spec']['switch_pC']!=0]
    assert len(spread)==16 and len(injection)==8
    study=select('jack-interlock')
    assert len(study)==9
    def burst(enabled,step):
        (x,)=[t for t in study if t['spec']['event']=='burst' and
              t['spec']['bridge_mute']==enabled and t['spec']['step_us']==step]
        return x
    b=burst(False,1)
    a=burst(True,1)
    assert all(a['spec'][k]==b['spec'][k] for k in ('event','level_mV','charge_ohm','step_us'))
    assert peak([a],'held')<1.e-5 and peak([b],'held')>1
    assert isclose(a['data']['peak_path_A'],b['data']['peak_path_A'],rel_tol=1.e-4)
    groups=[]
    for kind in ('insert','burst'):
        fine=[x for x in study if x['spec']['event']==kind and x['spec']['step_us']==.5]
        assert len(fine)==1
        def same(x):
            return {k:v for k,v in x['spec'].items() if k not in ('step_us','deck')}
        (coarse,)=[v for v in study if v['spec']['step_us']==1 and same(v)==same(fine[0])]
        delta=peak(fine,'release')-peak([coarse],'release')
        assert abs(delta)<.001
        groups.append(dict(event=kind,change_V=delta,coarse=coarse['key'],fine=fine[0]['key']))
    driver=data['jack-drive']
    assert driver['driver']['envelope_slew_V_per_ms']<10<driver['driver']['old_edge_V_per_ms']
    max_i=max(values(study,'peak_path_A'))
    active=[x for x in study if x['spec']['bridge_mute']]
    peak_case=max(active,key=lambda x:peak([x],'release'))
    assert .3<peak(active,'release')<.4
    result=dict(hardware_verified=False,release=False,automatic_playback=False,
        original_fast_release_V=baseline,original_no_release_V=held,late_600ms_V=max(x['after']['speaker_V'] for x in late),
        before_preset_V=preset(0),with_preset_V=preset(330),extended_peak_V=peak(extended,'release'),
        spread_V=peak(spread,'release'),injection_V=peak(injection,'release'),interlock_release_V=peak(active,'release'),
        interlock_release_case=peak_case['spec'],interlock_release_J=peak_case['data']['release']['speaker_J'],
        max_A=max_i,nominal_330_peak_W=max_i**2*330,burst_without_mute_V=peak([b],'held'),burst_muted_V=peak([a],'held'),
        convergence=groups,scope='Separate matched pairs. No acoustic limit. Both receiver shunts and advance bridge mute are required for the proposed controlled transfer. No physical shunt or bridge timing evidence.',
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in [Path(__file__)]+[E/(n+'.json') for n in FILES]})
    (E/'jack-decision.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print('J4',len(steps),'insertions,',len(study),'bridge cases, release',peak(active,'release'))


if __name__=='__main__':
    main()
