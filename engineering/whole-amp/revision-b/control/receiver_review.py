"""Compare wire, receiver and four-resistor pilot results by deck identity and observed output."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import u4_command as com
import u4_receiver as rec
import pilot_replay as test
import pilot_limits as pilot
import receiver_window as window
import u4_command_bounds as direct
import enable_trials as arm

E=pilot.E
MODES={'u4-command':com.MODES,'u4-receiver':rec.MODES,'pilot-replay':tuple(test.MODES)}
TESTED=('u4-command','u4-receiver','pilot-replay')
CONTEXT=('u4-inhibit','receiver-window','pilot-limits','local-enable','u4-command-bounds')


def read(key):
    p=E/(key+'.json')
    data=json.loads(p.read_text())
    assert data['release'] is False and data['hardware_verified'] is False
    for name,value in data['hashes'].items():
        file=(E/name if name.endswith('.json') else Path(__file__).parent/name)
        if name=='consent.py':file=E.parent/'power'/name
        if key!='u4-inhibit':
            assert sha256(file.read_bytes()).hexdigest()==value,name
    return data


def expect(item,mode,key):
    z=item['measure']
    assert abs(z['t_final']-.55)<1.e-7
    running=mode in {
        'u4-command':('gap',),
        'u4-receiver':('second_edge','no_trip'),
        'pilot-replay':('false_clock','narrow','startup')}[key]
    missing=mode in ('start_open','no_arm','late_start')
    if missing:
        assert z['highbus']<.01 and abs(z['before'])<.01
    else:
        assert 11.4<=z['before']<=12.6 and z['highpin']>=2
    if running:
        assert z['endgate']>.99 and z['endpin']>=2 and z['late']>=11.4 and z['max_late']<=12.6
    else:
        assert abs(z['endgate'])<.01 and z['endpin']<=.8
        assert max(abs(z[t]) for t in ('rail_after','late','max_late'))<.01
    assert -.01<=z['low'] and z['high']<=5
    actual='no start' if missing else 'on' if running else 'off'
    result=dict(rail_V=item['raw_V'],test=mode,late=actual,before_V=z['before'],after_V=z['rail_after'],
        at_60us_V=z['delay_low'],gate_60us=z['delay_gate'],B_latch=z['latch'])
    if key!='u4-command':
        assert z['inhibit_initial']<.8 and z['before_clock']<.01
        if mode in ('gap','short_gap','single','upper_short','health_drop','supply_short','dead_B'):
            assert z['delay_low']<.8 and z['delay_gate']<.5
        if mode in ('gap','short_gap','single','upper_short','wide','late_clock','late_edge'):
            assert z['pilot_after']>2 and z['q_first']<.4 and z['q_second']<.4
        if mode in ('false_clock','second_edge'):
            assert z['q_first']<.4 and z['q_second']>2 and z['latch']<.5
        if mode in ('supply_short','dead_B'):
            assert z['raw_end']<.01 and z['latch']<.5
        if mode=='trip':assert z['delay_gate']>.5 and z['latch']>.5
        if mode=='wide':assert z['delay_gate']>.5 and z['gate80']<.5
        if mode=='narrow':assert z['retrip']>.5 and z['latch']<.5
        if mode=='late_start':assert z['at_start']>.5
        result.update(pilot_185ms_V=z['pilot_after'],q_185ms_V=z['q_first'],q_196ms_V=z['q_second'],
            B_latch_before_late_edge=z['before_late'])
    if key=='pilot-replay':result.update(gate_80us=z['gate80'],pin_80us_V=z['after80'])
    return result


def decisions():
    baseline=read('u4-inhibit')
    known,sel,cap=com.original.inputs()
    assert baseline['hashes']==known
    by={r['rail']:r for r in baseline['rows'] if r['index']==0}
    report={}
    for key,module in zip(TESTED,(com,rec,test),strict=True):
        data=read(key)
        rows=data['rows']
        indexed={(r['mode'],r['raw_V']):r for r in rows}
        keys=[(k,v) for k in MODES[key] for v in (16.,27.)]
        assert set(keys)==set(indexed) and len(keys)==len(rows)
        output=[]
        for mode,v in keys:
            r=indexed[mode,v]
            deck,details=module.build(v,mode,by[v],sel,cap)
            assert details['applied']==r['applied'] and details['prior']==r['prior']
            assert set(r['measure'])==set(module.MEASURES)
            output.append(expect(r,mode,key))
        report[key]=output
    return report


def main():
    for module in (window,direct,arm,pilot):assert module.E==E
    for f in CONTEXT:read(f)
    stages=decisions()
    records=[Path(__file__)]+[E/(name+'.json') for name in TESTED+CONTEXT]
    controls=read('local-enable')['rows']
    assert sum(controls['requests'].values())==4096 and controls['pilot']['misses']==150
    assert read('pilot-limits')['selection']['accepted_at_500pF']
    d=dict(hardware_verified=False,release=False,stages=stages,
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in records},
        scope='Rebuild and hash the 54 completed decks. Require actual input, switch and bus measurements in each case. Preserve no-start controls, failed automatic restart, missed short events and deliberate false edges. Gate values are normalized switch commands. The switch current and bus discharge are separate.')
    (E/'pilot-review.json').write_text(json.dumps(d,allow_nan=False,indent=1)+'\n')
    for k,rows in stages.items():print(k,len(rows),{r['test']:r['late'] for r in rows})


if __name__=='__main__':main()
