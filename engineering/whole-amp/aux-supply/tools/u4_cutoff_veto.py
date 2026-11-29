"""Check raw-fed relay LED drive when the unheld U4 output disappears."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json

from u4_current_limit import MODEL, MODULE, branches, circuit, measures

REFERENCE = MODULE.parents[1]/'component-selection/heater-divider-rating/sources/ATL431A_TRANS.LIB'


def relay_driver(name, cap_nf, commanded):
    # Low-compliance limiting stage and LED diode are sensitivity models.
    return f"""
Rfeed{name} bus in{name} 390
Cin{name} in{name} 0 {cap_nf}n Rser=.1
Breg{name} in{name} an{name} I={commanded}*limit(V(in{name},an{name})/110,0,.0114)
D{name} an{name} led{name} optical
V{name} led{name} 0 0
"""


def veto_circuit(job):
    case, corner, ambient, output_cap, local_cap, loss, path = job
    deck = circuit(MODEL, corner, ambient, 1800, output_cap).replace('.tran 0 9.3m', '.tran 0 28m')
    # Open-load thermal shutdown keeps the original program load on U4.
    if loss == 'shutdown':
        deck = deck.replace('inp 0 inp temp', 'inp 0 enable temp')
        deck = deck.replace('Vfault ctl 0 PWL(0 0 2m 0 2.01m 1 4m 1 4.01m 0)',
                            'Vfault ctl 0 0')
        deck += 'Vstop stop 0 PWL(0 0 2m 0 2.01m 1)\nRpull raw enable 11k\nBstop enable 0 I=V(stop)*max(0,V(enable)-.35)\n'
    elif loss == 'short':
        deck = deck.replace('4m 1 4.01m 0','9.3m 1')
    # Drain connects to the driver bus. The reverse diode conducts only back to raw.
    bypass = 'Rforced raw bus .02\n' if path == 'shorted switch' else ''
    deck += f"""
.lib "{REFERENCE}"
Rtwelve res sense 33.2k
Rhyst bus sense 4.7Meg
Rlow sense 0 10k
Xthreshold cath sense 0 ATL431A_TRANS
Rgate raw gate 4.7k
Rsink gate cath 4.7k
Cgate raw gate 75p
Cmill gate bus 12p
Dprotect gate raw zg
.model zg D(Bv=15 Ibv=5m Cjo=100p)
Sfeed raw bus raw gate permit
.model permit sw(ron=20 roff=1e11 vt=1.6 vh=.05)
Dreverse bus raw body
.model body D(Is=2p)
Bhot raw bus I=2u*limit(V(raw,bus),0,1)
Rdrain bus 0 10k
{bypass}
.model optical D(Is=1e-15 N=3.5 Rs=8)
"""
    deck += relay_driver('main',local_cap,1)
    deck += relay_driver('bypass',local_cap,0 if path=='main only' else 1)
    # DC and edge networks from CB-008, on held logic with its reference valid.
    deck += """Rtop res dc 100k
Rbottom dc 0 33k
Ctop res dc 10p
Cbottom dc 0 30.303p
Vref ref 0 2.5
Cedge res edge 1n
Redge edge fast 1k
Rbias fast ref 10k
Cstray fast ref 7p
.model edgeclamp D(Is=1n)
Vhi hi 0 4.65
Vlo lo 0 .35
Dhi fast hi edgeclamp
Dlo lo fast edgeclamp
"""
    return deck


def simulate(job):
    case, corner, ambient, output_cap, local_cap, loss, path = job
    deck = veto_circuit(job)
    tests={'initial_a':'AVG I(Vmain) FROM=1.5m TO=1.9m','initial_v':'AVG V(res) FROM=1.5m TO=1.9m',
           'end_a':'MAX I(Vmain) FROM=26m TO=27m','bypass_end_a':'MAX I(Vbypass) FROM=26m TO=27m',
           'gate_v':'MAX V(raw,gate) FROM=1m TO=9m','held_raw':'MIN V(raw) FROM=2m TO=9m',
           'rail_fall':'WHEN V(res)=10.8 FALL=1','dc_fall':'WHEN V(dc)=2.67969925 FALL=1',
           'fast_fall':'WHEN V(fast)=2.44 FALL=1 TD=1.95m',
           'sag_a':'AVG I(Vmain) FROM=3.8m TO=3.9m',
           'added_raw_a':'AVG (I(Rgate)+I(Rdrain)) FROM=1.5m TO=1.9m'}
    if path!='shorted switch' and loss!='recover':
        tests['off_time']='WHEN I(Vmain)=10u FALL=LAST'
    for name,expr in tests.items():
        deck+=f'.meas tran {name} {expr}\n'
    result=measures(deck,tests)
    return dict(case=case,ambient_C=ambient,output_uF=output_cap,driver_input_nF_each=local_cap,
                loss=loss,path=path,raw_V=corner[0],deck_sha256=sha256(deck.encode()).hexdigest(),**result)


def main():
    source=branches()
    jobs=[(name,source[name],t,c,cap,loss,path) for name,t,c,cap,loss,path in
          product(('low','unloaded-bound'),(25,70),(10,22),(100,1000),('short','shutdown'),
                  ('both on','main only','shorted switch'))]
    jobs.extend((name,source[name],70,22,100,'recover',path)
                for name,path in product(('low','unloaded-bound'),('both on','main only')))
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(simulate,jobs))
    result=dict(reference_sha256=sha256(REFERENCE.read_bytes()).hexdigest(),
                regulator_sha256=sha256(MODEL.read_bytes()).hexdigest(),rows=rows)
    (MODULE/'results/u4-cutoff-veto.json').write_text(json.dumps(result,indent=1)+'\n')


if __name__=='__main__':
    main()
