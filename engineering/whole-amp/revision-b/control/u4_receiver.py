"""Exercise a retained local inhibit with actual pilot and switch nodes on the U4 fixture."""
from pathlib import Path
from hashlib import sha256
import sys
import json
import u4_command as command

original=command.original
E=original.E
MODES=('gap','trip','no_arm','short_gap','dead_B','start_open','second_edge','late_edge','health_drop','no_trip')
MEASURES=dict(command.MEASURES,
    pilot_at_arm='FIND V(pilot) AT=.0099',
    inhibit_initial='MAX V(efpin) FROM=0 TO=.00999',
    before_clock='MAX V(bus) FROM=0 TO=.00999',
    pilot_ok='MIN V(pilot) FROM=.15 TO=.179',
    pilot_min='MIN V(pilot) FROM=.180 TO=.181',
    pilot_after='FIND V(pilot) AT=.185',
    clear_min='MIN V(delayed) FROM=.180 TO=.181',
    q_before='MIN V(qout) FROM=.15 TO=.179',
    q_after='FIND V(qout) AT=.180060',
    q_first='FIND V(qout) AT=.185',
    q_second='FIND V(qout) AT=.196',
    q_late='FIND V(qout) AT=.549',
    first_off='MAX V(efpin) FROM=.18006 TO=.189',
    pilot_late='FIND V(pilot) AT=.549',
    head_late='FIND V(head) AT=.549',
    peak_post='MAX V(bus) FROM=.190 TO=.549',
    before_late='FIND V(latchB) AT=.379',
    peak_monitor='MAX I(RvddB) FROM=.150 TO=.179',
    peak_pin='MAX I(Rdriver) FROM=.150 TO=.179',
    current_after='FIND I(RvddB) AT=.549')


def build(v,mode,ref,sel,cap):
    assert mode in MODES
    source={'short_gap':'gap','second_edge':'gap','late_edge':'gap'}.get(mode,mode)
    if mode in ('no_arm','health_drop','no_trip'):source='steady'
    d,w=command.build(v,source,ref,sel,cap)
    d=d[:d.index('.meas tran')]
    # Move only the pilot components. The switch input retains its own source and hysteresis model.
    for part in ('Slead sender','Rpd1','Rpd2','Cwire','Vz2'):
        d=command.change(d,part+' efpin ',part+' pilot ')
    assert 'Rsh esource efpin 248k' in d and 'V(efpin)>2' in d
    if mode=='short_gap':d=command.change(d,'.182 0 .182001 1','.180100 0 .180101 1')
    clocks=[.010] if mode!='no_arm' else []
    if mode=='second_edge':clocks.append(.190)
    if mode=='late_edge':clocks.append(.380)
    times=''.join(f' {t:.8f} 0 {t+.0000001:.8f} 1 {t+.0000021:.8f} 1 {t+.0000022:.8f} 0' for t in clocks)
    health=' .180 1 .180001 0 .1801 0 .180101 1' if mode=='health_drop' else ''
    clock='PWL(0 0'+times+')' if clocks else '0'
    d=d.replace('Independent local returns at SHDN.', 'Separate the pilot from the switch pin.')
    d+=f"""* Local latch equivalent. The pulses already represent rising edges after qualification.
* A separate contact still blocks all higher power. This deck exercises only the 12 V subassembly.
Vhealthy healthy 0 PWL(0 0 .00499 0 .005 1{health})
Vclock edge 0 {clock}
Bcmp decision 0 V=if(V(pilot)>1.65,1,0)
Rdetect decision delayed 1k
Cdetect delayed 0 36.0674n
* Impose a 25 us step to the midpoint. Reset has priority. No assertion of IC timing.
Bok valid 0 V=if(V(healthy)>.5,if(V(delayed)>.5,1,0),0)
Bcharge capture 0 V=if(V(valid)<.5,0,if(V(edge)>.5,1,if(V(store)>.5,1,0)))
Rcapture capture store 100
Ccapture store 0 1n
Bqout qout 0 V=if(V(store)>.5,3.3,0)
Rdriver qout efpin 1k
Rlocal1 efpin 0 27.4k
Rlocal2 efpin 0 27.4k
Cpin efpin 0 100p
.save V(pilot) V(valid) V(healthy) V(edge) V(store) V(qout) V(delayed) I(Rdriver)
"""
    d+=''.join(f'.meas tran {k} {spec}\n' for k,spec in MEASURES.items())+'.end\n'
    return d,dict(mode=mode,raw_V=v,prior=w['applied'],edges_s=clocks,applied=original.trace.stamp(d))


def run(folder):
    hashes,sel,cap=original.inputs()
    base=json.loads(command.BASE.read_text())
    assert hashes==base['hashes']
    byrail={r['rail']:r for r in base['rows'] if r['index']==0}
    rows=[]
    for mode in MODES:
        for v in (16.,27.):
            d,info=build(v,mode,byrail[v],sel,cap)
            q=original.solve(folder,d,MEASURES,info)
            rows.append(q)
            z=q['measure']
            print(v,mode,*[z[k] for k in ('pilot_at_arm','before','q_after','pilot_after','q_second','rail_after','latch','max_late')],flush=True)
    sources=[command.BASE,Path(__file__),Path(original.__file__),Path(command.__file__)]
    result=dict(hardware_verified=False,release=False,rows=rows,
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in sources},
        scope='Two endpoint decks at 27 C. Disable the A lead. Use an ideal upstream 3.3 V supply and hold health low for 5 ms. Use conditioned clock events, a 1.65 V comparator and a 25 us midpoint lag. A second edge is a deliberate challenge, not an operating instruction. Keep the B latch connected to the pilot throughout. Do not override a prior trip. This is a logic equivalent, not a device model. No power ramp, actual operator control, welded contact, temperature or mechanical proof.')
    (E/'u4-receiver.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
