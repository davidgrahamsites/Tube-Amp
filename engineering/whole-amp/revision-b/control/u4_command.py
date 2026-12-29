"""Exercise the B shutdown lead through a lost command, with and without retained inhibition."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import u4_inhibit as original

E=original.E
BASE=E/'u4-inhibit.json'
MODES=('trip','wire_open','gap','start_open','dead_B','gap_hold')
MEASURES=dict(
    t_final='MAX time',before='MIN V(bus) FROM=.150 TO=.179',
    highpin='MIN V(efpin) FROM=.150 TO=.179',vdd='MIN V(vddB) FROM=.150 TO=.179',
    feed_a='MAX I(Rfeed) FROM=.150 TO=.179',raw_a='MAX I(RvddB) FROM=.150 TO=.179',
    high='MAX V(efpin)',low='MIN V(efpin)',highbus='MAX V(bus)',
    pulse_low='MIN V(efpin) FROM=.180 TO=.181',pulse_gate='MIN V(egate) FROM=.180 TO=.181',
    five_ms='FIND V(efpin) AT=.185',delay_low='FIND V(efpin) AT=.180060',
    delay_gate='FIND V(egate) AT=.180060',raw_end='FIND V(vddB) AT=.549',
    endpin='FIND V(efpin) AT=.549',endgate='FIND V(egate) AT=.549',
    latch='FIND V(latchB) AT=.549',ever_latched='MAX V(latchB)',
    lowbus='MIN V(bus) FROM=.180 TO=.190',late='MIN V(bus) FROM=.46 TO=.549',
    max_late='MAX V(bus) FROM=.46 TO=.549',
    rail_after='FIND V(bus) AT=.549',carrier_after='FIND V(eout) AT=.549',
    peak_upper='MAX I(Rcommand)',peak_sense='MAX I(RvddB)',
    peak_ref1='MAX I(Vz1)',peak_ref2='MAX I(Vz2)')


def change(text,key,value):
    assert text.count(key)==1,key
    return text.replace(key,value)


def build(v,mode,old,sel,cap):
    # Keep A's actuator lead disconnected in every case. B must remove the upstream drive by itself.
    d,_,info=original.build(v,'spread' if v==16 else 'compact',0,sel,cap)
    assert info['applied']==old['applied']
    d=d[:d.index('.meas tran')]
    d=change(d,'XSUPB vddB senseB 0 efpin','XSUPB vddB senseB 0 sender')
    if mode!='trip':
        d=change(d,'Bshort faultload 0 I=V(faultload)*(1e-12+10.0*V(ctl))','Ropenfault faultload 0 1T')
    # Keep the original 2.48 V and 248 kOhm source on the actual SHDN pin.
    # A separate set of static checks uses the full input-current allowance.
    link='1'
    if mode in ('wire_open','gap','gap_hold'):
        end=' .182 0 .182001 1' if mode!='wire_open' else ''
        link=f'PWL(0 1 .180 1 .180001 0{end})'
    if mode=='start_open':link='0'
    permit='PWL(0 1 .180100 1 .180101 0)' if mode=='gap_hold' else '1'
    kill='PWL(0 0 .180 0 .180001 1)' if mode=='dead_B' else '0'
    d+=f"""* B trial. Command source and RESET at supervisor B. Independent local returns at SHDN.
Vlink intact 0 {link}
Vrun allow 0 {permit}
Vkill kill 0 {kill}
.model WIRE SW(Ron=0.50 Roff=1e12 Vt=.5 Vh=.05)
.model FAULT SW(Ron=.1 Roff=1e12 Vt=.5 Vh=.05)
Sdead vddB 0 kill 0 FAULT
Spermit vddB top allow 0 WIRE
Rcommand top sender 30k
Slead sender efpin intact 0 WIRE
Rpd1 efpin 0 43.2k
Rpd2 efpin 0 43.2k
Cwire efpin 0 500p
Vz1 sender refA 0
Vz2 efpin refB 0
Bz1 refA 0 I=max(0,(V(refA)-2.475)/10)
Bz2 refB 0 I=max(0,(V(refB)-2.525)/10)
.save V(sender) V(intact) V(allow) I(Rcommand) I(RvddB) I(Vz1) I(Vz2)
"""
    if mode=='gap_hold':
        # With both leads open, model the transmitter pads and their leakage explicitly.
        d+='Cpad sender 0 100p\nRpad sender 0 10Meg\nRtopLeak top 0 100Meg\n'
    d+=''.join(f'.meas tran {k} {spec}\n' for k,spec in MEASURES.items())+'.end\n'
    data=dict(mode=mode,raw_V=v,prior=info['applied'],applied=original.trace.stamp(d))
    return d,data


def run(folder):
    known,sel,cap=original.inputs()
    base=json.loads(BASE.read_text())
    assert known==base['hashes']
    ref={r['rail']:r for r in base['rows'] if r['index']==0}
    rows=[]
    for mode in MODES:
        for v in (16.,27.):
            d,info=build(v,mode,ref[v],sel,cap)
            q=original.solve(folder,d,MEASURES,info)
            z=q['measure']
            rows.append(q)
            print(v,mode,*[z[k] for k in ('before','highpin','delay_low','delay_gate','rail_after','latch','max_late','raw_a')],flush=True)
    files=[BASE,Path(__file__),Path(original.__file__)]
    result=dict(hardware_verified=False,release=False,rows=rows,hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in files},
        scope='LT3086 and the prior two cutoff models. Detector A actuator lead open. Preserve the independent supply of B. Assume 500 pF, a 0.5 ohm connection and two piecewise shunts with different knees. Open the link for 2 ms or hold it open. Only in gap_hold, add 100 pF with 10 megohms at the sender and 100 megohms on the open feed. Remove drive by prescription 100 us after that gap starts. No claim that a detector can time, retain or clear that command.')
    (E/'u4-command.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
