"""Exercise cascaded cutoff startup with both switches healthy or one failed short."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json

from protected_input_short import fault
from electronic_fuse_startup import LIMIT_A, MODEL, NORMAL_DEMAND, RESULTS, SLEW, circuit, measures


def start(case):
    raw, mode, crisscross, temp, limit, sign, cap = case
    tolerance=1.01*1.006*(1.005+.1/7.8)-1
    feed=7.8*(1+sign*tolerance)
    first, second = (SLEW[k] for k in crisscross)
    base=circuit(MODEL,(raw,feed,NORMAL_DEMAND,'two cutoff switches'),temp,1800,cap)
    # Ramp 2 starts when a separate UVLO comparator on the intermediate rail
    # reaches 15.9 V. The integrator starts at zero; a one-way ramp is valid
    # only for the single-monotone enable trial, not a falling or bouncing rail.
    stage1 = ('Rfailed1 sin sw1 .001' if mode=='first_short' else
              f'Bfirst sin sw1 I=limit((min(V(cmd1),V(sin))-V(mid))/.1,0,{limit})')
    stage2 = ('Rfailed2 mid sw2 .001' if mode=='second_short' else
              f'Bsecond mid sw2 I=limit((min(V(cmd2),V(mid))-V(eout))/.1,0,{limit})')
    old=f'Vraw raw 0 PWL(0 0 .0001 {raw})\nRfeed raw src {feed}\nCin src 0 1u Rser=.02'
    new=f'''Vraw raw 0 PWL(0 0 .000095 0 .0001 {raw})
Rsocketin raw sin .02
Ictrl1 sin 0 .0017
Vcmd1 cmd1 0 PWL(0 0 .0001 0 {.0001+raw/first} {raw})
{stage1}
V1mon sw1 mid 0
Cmid mid 0 1u Rser=.02
Bcontrol mid 0 I=limit(V(mid)/5,0,1)*.0017
Btime 0 cmd2 I=if(V(mid)>15.9,{second},0)
Ccommand cmd2 0 1
Rleakcmd cmd2 0 1G
{stage2}
V2mon sw2 eout 0
Cout2 eout 0 1u Rser=.02
Rsocketout eout head .02
Rfeed head src {feed}
Cin src 0 330n Rser=.02'''
    assert old in base
    deck=base.replace(old,new).replace('PWL(0 0 2m 0 2.01m 1 4m 1 4.01m 0)','0')
    deck=deck.replace('.tran 0 9.3m 0 1u','.tran 0 48m 0 5u')
    values={'out_v':'FIND V(res) AT=47.9m','u4_in_v':'FIND V(src) AT=47.9m','intermediate_v':'FIND V(mid) AT=47.9m','end_time':'MAX time'}
    for n,v in [(1,'V(sin,mid)'),(2,'V(mid,eout)')]:
        values.update({f'current_{n}':f'MAX I(V{n}mon)',f'energy_{n}':f'INTEG ({v}*I(V{n}mon)) FROM=0 TO=48m',
                       f'peak_{n}':f'MAX ({v}*I(V{n}mon))',
                       f'at_limit_{n}':f'INTEG if(I(V{n}mon)>{.99*limit},1,0) FROM=0 TO=48m'})
    deck += ''.join(f'.meas tran {k} {v}\n' for k,v in values.items())
    output=measures(deck,list(values))
    assert abs(output['end_time']-.048)<1e-7
    return dict(raw_V=raw,mode=mode,stage_ramps=crisscross,ambient_C=temp,limit_A=limit,feed_ohm=feed,output_uF=cap,deck_sha256=sha256(deck.encode()).hexdigest(),**output)


def fault_envelope(pair=(3.9,3.9)):
    output = {}
    for mode,cap in [('first_short',1e-6),('second_short',2e-6)]:
        # If the second switch fails short, both local capacitors discharge
        # through the feed after the healthy upstream cutoff latches.
        rows=[fault(v,i,state,signs,pair=pair,local_cap_F=cap)
              for v,i,state,signs in product((16.,27.),LIMIT_A,('intact','R801_short','R802_short'),
                                               product((-1,1),repeat=2))]
        output[mode]=dict(cap_after_survivor_F=cap,cases=len(rows),
                          worst_survivor_J=max(r['eFuse_limit_J'] for r in rows),
                          worst_survivor_W=max(r['maximum_eFuse_W'] for r in rows),
                          maximum_resistor_energy_J=max(max(r['resistor_energy_J']) for r in rows),
                          maximum_resistor_limited_W=max(max(r['resistor_limited_W']) for r in rows))
    return output


def main():
    cases=list(product((16.25,27.),('healthy','first_short','second_short'),(('slow','fast'),('fast','slow')),(25,70),LIMIT_A,(-1,1),(10,22)))
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(start,cases))
    hard_short = dict(positions=['carrier output to ground with either switch still healthy','intermediate to ground with first switch healthy'],
                      max_bank_V=27.,upper_limit_A=LIMIT_A[1],max_limit_s=.202,
                      limited_switch_W=27*LIMIT_A[1],limited_switch_J=27*LIMIT_A[1]*.202,
                      scope='Upper sustained-limit rectangle, excludes initial current spike, local capacitors and line-inductance energy. Second switch cannot interrupt a short at its input. With first switch failed short an intermediate fault is a reservoir-fuse fault.')
    report=dict(checkpoint='CB-148',cases=rows,downstream_hard_short=fault_envelope(),direct_node_short=hard_short,charge_limit_A=LIMIT_A,LT3086_model_sha256=sha256(MODEL.read_bytes()).hexdigest(),
                scope='Stiff energised source applied in 5 us. 40 mOhm total carrier contacts. Two separate max ground currents, independent 1 uF local capacitors, 10 or 22 uF regulator load. Ramp 2 enabled by the sensed 15.9 V intermediate node. Imposed ideal switch current control and 1 mOhm fault. No reverse feed, clamp inductance, real SOA, or internal silicon timing. The failed-first switch lets the intermediate capacitor charge from the bank without a current limit; model peak depends on imposed resistance and rise time.')
    (RESULTS/'dual-cutoff-startup.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
