"""Test local LT3086 capacitors with the two modeled TPS26630 interrupters and the new feed pair."""
from itertools import product
from pathlib import Path
from hashlib import sha256
import json
import sys

REV=Path(__file__).resolve().parents[1]
AUX=REV.parent/'aux-supply/tools'
sys.path.insert(0,str(AUX))
from dual_cutoff_startup import LIMIT_A,SLEW,circuit,MODEL,measures
from check_u4_pulse_memory import MODEL_HASHES


def make(case):
    raw,mode,rates,temp,limit,feed,cin,cout=case
    first,second=(SLEW[k] for k in rates)
    # 396.215 mA total allocation minus 25 mA ground allowance and 1.3 mA preload.
    deck=circuit(MODEL,(raw,feed,.370,'revision B'),temp,1800,cout)
    assert deck.count('Rcomp mon lag 976')==1
    # Use the revised total charge at the LT3086 input. Do not merge the 1 uF breaker capacitors.
    stage1=('Rfailed1 sin sw1 .001' if mode=='first' else
              f'Bfirst sin sw1 I=limit((min(V(cmd1),V(sin))-V(mid))/.1,0,{limit})')
    stage2=('Rfailed2 mid sw2 .001' if mode=='second' else
              f'Bsecond mid sw2 I=limit((min(V(cmd2),V(mid))-V(eout))/.1,0,{limit})')
    new=f"""Vraw raw 0 PWL(0 0 .000095 0 .0001 {raw})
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
Cin src 0 {cin}u Rser=.02"""
    before=f'Vraw raw 0 PWL(0 0 .0001 {raw})\nRfeed raw src {feed}\nCin src 0 1u Rser=.02'
    for a,b in [(before,new),('PWL(0 0 2m 0 2.01m 1 4m 1 4.01m 0)','0'),('.tran 0 9.3m 0 1u','.tran 0 55m 0 3u')]:
        assert deck.count(a)==1
        deck=deck.replace(a,b)
    vals={'final_v':'FIND V(res) AT=54.9m','peak_v':'MAX V(res)','late_v':'MIN V(res) FROM=50m TO=55m',
          'input_v':'FIND V(src) AT=54.9m','feed_peak':'MAX I(Rfeed)','feed_min':'MIN I(Rfeed)',
          'charge_j':'INTEG (V(head,src)*I(Rfeed)) FROM=0 TO=55m','end_time':'MAX time'}
    for n,v in [(1,'V(sin,mid)'),(2,'V(mid,eout)')]:
        vals.update({f'i{n}':'MAX I(V%dmon)'%n,f'w{n}':f'MAX ({v}*I(V{n}mon))',
         f'j{n}':f'INTEG ({v}*I(V{n}mon)) FROM=0 TO=55m',
         f't{n}':f'INTEG if(I(V{n}mon)>{.99*limit},1,0) FROM=0 TO=55m'})
    deck+=''.join(f'.meas tran {k} {v}\n' for k,v in vals.items())
    return deck,list(vals)


def simulate(folder,case):
    deck,keys=make(case)
    sha=sha256(deck.encode()).hexdigest()
    path=folder/f'u4-new-{sha}.json'
    if path.is_file():return json.loads(path.read_text())
    result=measures(deck,keys,timeout=240)
    assert abs(result['end_time']-.055)<1e-7
    record=dict(zip('volts shorted slew temp limit feed_ohm input_uF output_uF'.split(),case))
    record.update(result,deck_sha256=sha)
    record['settled']=record['late_v']>=11.4 and record['peak_v']<=12.6
    path.write_text(json.dumps(record,allow_nan=False))
    print(*case,record['final_v'],record['peak_v'],record['t1'],record['t2'],flush=True)
    return record


def main(folder,max_cases=0):
    digest=sha256(MODEL.read_bytes()).hexdigest()
    assert digest==MODEL_HASHES['LT3086.sub']
    rates=[('slow','fast'),('fast','slow')]
    jobs=list(product((16.,27.),('both good','first','second'),rates,(25,70),LIMIT_A,(5.36176,6.605),(15,35),(90,150)))
    for i in (0,95,192,383):simulate(folder,jobs[i])
    if max_cases:return
    rows=[simulate(folder,case) for case in jobs]
    result=dict(hardware_verified=False,model=digest,
        scope='LT3086 model with its enable asserted. Fixed upstream rail. Unidirectional limits and rate commands for monotonic startup only. No latch timing, genuine crossover behavior, source wiring inductance or thermal qualification.',
        rows=rows,passed=sum(r['settled'] for r in rows))
    print('Passed',result['passed'],len(rows))
    (REV/'evidence/u4-start.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':main(Path(sys.argv[1]),len(sys.argv)>2)
