"""CB-087. Exercise both interlock inputs with the TI TLV170x vendor family model."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import re
import subprocess
import sys
from output_thermal_budget import RESULTS
from regulator_bank import EXE

MODEL_HASH='e606ad9020c40cbbf23feacfa512a3c32954bedc4a8bcf34c9b420f4566aeca7'


def run(args, chip="TLV1701", capacitance=(0,0), steady=None, surge=(440,550), conditioning=None):
    model,logic,loading,edge=args
    upper, lower, inj=(996000,2500,300000) if chip=="TLV9022" else (998000,2490,301000)
    before, after=surge
    open_drop,closed_drop=(30,1.5) if steady is None else (steady,steady)
    deck=f"""PA supply precharge interlock comparators
.lib "{model}"
Vplus logic 0 {logic}
Vref ref 0 2.5
Vraw raw 0 PWL(0 {before} 1m {before} {1+edge}m {after} 2m {after} {2+edge}m {before})
Vdrop raw post PWL(0 {open_drop} .4m {open_drop} {.4+edge}m {closed_drop} 1.5m {closed_drop} {1.5+edge}m {open_drop})
Rpretop raw a {upper}
Rprebot a 0 7.5k
Rpreinj a 0 {inj}
Rposttop post b {upper}
Rpostbot b 0 7.5k
Rpostinj b ref {inj}
Rraw raw rawpin 460k
Rrawbot rawpin 0 {lower}
Xdrop b a logic 0 small {chip}
Xraw ref rawpin logic 0 valid {chip}
Rpull1 logic small 5.1k
Rpull2 logic valid 5.1k
Cload1 small 0 {loading}p
Cload2 valid 0 {loading}p
.options method=gear
.tran 0 2.6m 0 .1u
"""
    checks=[('open','small','.2m'),('closed','small','.7m'),('open_again','small','1.8m'),
            ('normal','valid','.2m'),('veto','valid','1.3m'),('normal_again','valid','2.4m')]
    for pin,pf in zip(('a','b'),capacitance):
        if pf:
            deck+=f'Cstray{pin} {pin} 0 {pf}p\n'
    if conditioning is not None:
        resistance,nf,leak=conditioning
        deck+=f'Rqual small filtered {resistance}\nCqual filtered 0 {nf}n\nIleak filtered 0 {leak}u\n'
        deck+='.meas tran filtmin MIN V(filtered) FROM=.2m TO=2.5m\n'
        deck+='.meas tran filtmax MAX V(filtered) FROM=.2m TO=2.5m\n'
        if steady is None:
            deck+='.meas tran recognize_close TRIG V(b,a) VAL=0 TD=.35m RISE=1 TARG V(filtered) VAL=3.33 TD=.35m RISE=1\n'
            deck+='.meas tran recognize_open TRIG V(b,a) VAL=0 TD=1.45m FALL=1 TARG V(filtered) VAL=1.51 TD=1.45m FALL=1\n'
    if steady is not None:
        deck+=f'Bwrong wrong 0 V=if(V(small){">" if steady>8 else "<"}{logic/2},1,0)\n'
        deck+='.meas tran wrong_s INTEG V(wrong) FROM=.2m TO=2.5m\n'
    for label,node,at in checks:
        deck+=f'.meas tran {label} FIND V({node}) AT={at}\n'
    if steady is None:
        deck+=f'.meas tran raw_delay TRIG V(rawpin) VAL=2.5 RISE=1 TARG V(valid) VAL={logic/2} FALL=1\n'
        deck+=f'.meas tran drop_delay TRIG V(b,a) VAL=0 RISE=1 TARG V(small) VAL={logic/2} RISE=1\n'
    deck+='.end\n'
    with TemporaryDirectory(prefix='renegade-tlv-') as td:
        p=Path(td)/'witness.cir';p.write_text(deck)
        proc=subprocess.run([EXE,'-b',str(p)],capture_output=True,timeout=60)
        log=p.with_suffix('.log').read_bytes().decode('utf-16le')
        if proc.returncode: raise RuntimeError(log[-2800:])
        def number(label):
            row=next((l for l in log.splitlines() if l.startswith((label+':',label+'='))),None)
            if row is None:raise RuntimeError(log[-1800:])
            return float(re.search(r'=\s*([-+.\deE]+)',row)[1])
        results={k:number(k) for k,_,_ in checks}
        if steady is None:
            results.update(raw_s=number('raw_delay'),drop_s=number('drop_delay'))
        else:
            results.update(wrong_s=number('wrong_s'),actual_drop_V=steady,surge_V=surge,stray_pF=capacitance)
        if conditioning is not None:
            results.update(filter_corner=conditioning,filtered_min_V=number('filtmin'),filtered_max_V=number('filtmax'))
            if steady is None:
                results.update(close_s=number('recognize_close'),open_s=number('recognize_open'))
    return dict(logic_V=logic,load_pF=loading,ramp_ms=edge,**results)


if __name__=='__main__':
    model=Path(sys.argv[1]).resolve()
    assert sha256(model.read_bytes()).hexdigest()==MODEL_HASH
    with ThreadPoolExecutor(max_workers=3) as pool:
        runs=list(pool.map(run,product([model],(4.75,5.25),(15,100),(.001,.1))))
    (RESULTS/'precharge-comparator.json').write_text(json.dumps(dict(model_sha256=MODEL_HASH,rows=runs),indent=1)+'\n')
