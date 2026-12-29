"""Carry the revised four-resistor pilot into the retained inhibit, including a failed timing case."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import u4_receiver as rx
import pilot_limits as pick

command=rx.command
old=rx.original
E=old.E
MODES={'gap':'gap','single':'short_gap','wide':'short_gap','trip':'trip',
       'upper_short':'short_gap','startup':'no_trip','late_start':'no_trip','narrow':'short_gap',
       'false_clock':'second_edge','late_clock':'late_edge','supply_short':'dead_B'}
MEASURES=dict(rx.MEASURES,
     after50='FIND V(efpin) AT=.180050',after80='FIND V(efpin) AT=.180080',
     first150='MAX V(bus) FROM=0 TO=.149',at_start='FIND V(latchB) AT=.149',
     at60='FIND V(pilot) AT=.180060',gate80='FIND V(egate) AT=.180080',
     retrip='MIN V(egate) FROM=.18 TO=.181',recheck='FIND V(efpin) AT=.183',
     lead_peak='MAX V(pilot)',receiver_min='MIN V(efpin)',
     b_ready='FIND V(vddB) AT=.007',last_gate='MAX V(egate) FROM=.46 TO=.549')


def build(v,mode,ref,sel,cap):
    d,w=rx.build(v,MODES[mode],ref,sel,cap)
    d=d[:d.index('.meas tran')]
    ch=command.change
    weak=mode in ('single','wide','upper_short','narrow')
    c=1000 if mode=='wide' else 500
    resist=3*9800 if mode=='upper_short' else 4*10000
    target=1.33617 if weak else 1.65
    d=ch(d,'Rcommand top sender 30k',f'Rcommand top sender {resist}')
    d=ch(d,'Cwire pilot 0 500p',f'Cwire pilot 0 {c}p')
    d=ch(d,'Rpd1 pilot 0 43.2k','Rpd1 pilot 0 '+('69360' if weak else '68000'))
    d=ch(d,'Rpd2 pilot 0 43.2k','Iin 0 pilot 1u' if weak else 'Rpd2 pilot 0 68000')
    d=ch(d,'V(pilot)>1.65',f'V(pilot)>{target}')
    d=ch(d,'.00499 0 .005 1','.00699 0 .007 1')
    if mode=='narrow':
        d=ch(d,'.180100 0 .180101 1','.180010 0 .180011 1')
    if mode=='late_start':
        d=ch(d,'Vclock edge 0 PWL(0 0 0.01000000 0 0.01000010 1 0.01000210 1 0.01000220 0)',
               'Vclock edge 0 PWL(0 0 0.15000000 0 0.15000010 1 0.15000210 1 0.15000220 0)')
        w['edges_s']=[.150]
    assert 'Rdriver qout efpin 1k' in d and 'Rsh esource efpin 248k' in d
    assert 'V(efpin)>2' in d and 'RopenA adrain 0 100Meg' in d
    d+=''.join(f'.meas tran {key} {spec}\n' for key,spec in MEASURES.items())+'.end\n'
    return d,dict(mode=mode,raw_V=v,edges_s=w['edges_s'],cap_pF=c,series_ohm=resist,
        single_return=weak,threshold_V=target,prior=w['applied'],applied=old.trace.stamp(d))


def run(folder):
    hashes,sel,cap=old.inputs()
    base=json.loads(command.BASE.read_text())
    assert hashes==base['hashes']
    byrail={r['rail']:r for r in base['rows'] if r['index']==0}
    lim=E/'pilot-limits.json'
    calc=json.loads(lim.read_text())['selection']
    assert calc['count']==4 and calc['each_ohm']==10000 and calc['return_each_ohm']==68000
    rows=[]
    for mode in MODES:
        for v in (16.,27.):
            d,info=build(v,mode,byrail[v],sel,cap)
            q=old.solve(folder,d,MEASURES,info)
            rows.append(q)
            z=q['measure']
            print(v,mode,*[z[k] for k in ('pilot_at_arm','before','delay_low','delay_gate','gate80','q_second','rail_after','latch')],flush=True)
    paths=[Path(__file__),Path(pick.__file__),lim,command.BASE,Path(rx.__file__),Path(command.__file__),Path(old.__file__)]
    report=dict(hardware_verified=False,release=False,rows=rows,
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},
        scope='Hold the model reset through 7 ms. Use an ideal event at 10 ms unless specified. Keep the original latch and open A output. Single-return cases have the other return open, 1 uA opposing the fall and an effective 1.33617 V trip including overdrive. Use a 25 us lag to midpoint. For upper_short, use three remaining 9.8 kOhm parts. The fault width is between corresponding points of the 1 us link transitions. Leave both B shunts active. There is no model of the real control power source, qualification electronics, functional safety or downstream contact action.')
    (E/'pilot-replay.json').write_text(json.dumps(report,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
