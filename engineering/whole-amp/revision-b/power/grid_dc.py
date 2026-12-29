"""Solve a single warm 6CA7 with fixed supplies. Compare local leakage with the common-source model."""
from pathlib import Path
import json
import sys
from itertools import product
from scipy.optimize import root
from grid_paths import E,LINES,check_deck,read,sha
from warm_net import hold
from pulse_windows import currents

PRIMARY=90.52235
GRID=221500.


def solve(rail,screen,source,ua,rs=1874.,rg=GRID):
    pin=source+ua*1.e-6*rg
    # This is an injected external leakage current. Leave the cathode equation independent.
    def residual(v):
        a,s,k=v
        ia,ig2,ig1=currents(a-k,s-k,pin-k)
        assert ig1==0
        total=ia+ig2
        local=k-total
        return [a-rail+ia*PRIMARY,s-screen+ig2*rs,22*(min(.125,max(0.,local/22.))+local/100000-total)]
    z=root(residual,[rail-3,screen-10,1],tol=1.e-11)
    assert max(abs(v) for v in residual(z.x))<1.e-7
    a,s,k=z.x
    ia,i2,i1=currents(a-k,s-k,pin-k)
    assert i1==0 and 0<=ia+i2<.125 and 0<=k<2.9
    return dict(plate_supply_V=rail,screen_source_V=screen,common_V=source,pin_uA=ua,
        Rgrid_ohm=rg,Rscreen_ohm=rs,pin_V=pin,gk_V=pin-k,anode_V=a,screen_V=s,cathode_V=k,
        tube_A=ia+i2,plate_W=ia*(a-k),screen_W=i2*(s-k),feed_W=i2*i2*rs,path_W=rg*ua**2*1.e-12)


def check_spice(model,q):
    deck=f"""Socket DC check
{model}
Vplate raw 0 {q['plate_supply_V']}
Vscreen rail 0 {q['screen_source_V']}
Vbias common 0 {q['common_V']}
Rplate raw a {PRIMARY}
Rscreen rail s {q['Rscreen_ohm']}
Rreturn f common {q['Rgrid_ohm']*(220/221.5)}
Rstop f g {q['Rgrid_ohm']*(1.5/221.5)}
Ipin 0 g {q['pin_uA']}u
Xsocket a s g k 6CA7
Blimit k sense I=min(0.125,max(0,0.125/(1.5+1.25)*V(k,sense)))
Clocal k sense 220u
Rrelease k sense 100k
Rsense sense 0 1
.options reltol=1e-8 abstol=1e-12 vntol=1e-10 gmin=1e-13
.end
"""
    sp=hold.SP
    sp.load(deck)
    try:
        sp.cmd('op')
        values={key:float(sp.vector('v('+node+')')[0]) for key,node in
                [('anode_V','a'),('screen_V','s'),('pin_V','g'),('cathode_V','k'),('tube_A','sense')]}
        err=max(abs(q[k]-v) for k,v in values.items() if k!='tube_A')
        assert err<.0001 and abs(q['tube_A']-values['tube_A'])<1.e-6,(err,q,values)
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    from hashlib import sha256
    return dict(deck=sha256(deck.encode()).hexdigest(),max_node_error_V=err,shunt_error_A=abs(q['tube_A']-values['tube_A']))


def run(folder):
    model=check_deck((folder/'warm-220.cir').read_text())
    paths=[Path(__file__),Path(__file__).with_name('grid_paths.py'),Path(__file__).with_name('pulse_windows.py'),
           E/'socket-paths.json',E/'bias-pickups.json',E/'output-source.json']
    cases=[]
    sources=read(E/'output-source.json')['rows']
    for v in LINES:
        old=E/f'combined-offCguard-{v}.json'
        assert next(a for a in sources if a['line_V']==v)['origin']==sha(old)
        seed=read(old)['runs'][-1]['initial_slow_nodes_V']
        p=seed['b_main']
        s=min(375.,seed['b_screen']-6.)
        cases.append((v,'initial trial',p,s,seed['bias_grid']))
        paths.append(old)
    for n in read(E/'bias-pickups.json')['example']:
        cases.append((n['line_V'],'held fault voltage',480.,375.,n['JP027_2_V']))
    cases.append((None,'hypothetical loss',480.,375.,-30.))
    trials=[]
    checks=[]
    for line,mode,p,s,bias in cases:
        results=[solve(p,s,bias,u,r,g) for u,r,g in product((0.,1.5,10.,20.),(1726.,1874.),(219285.,221500.,223715.))]
        for q in results:
            if q['Rgrid_ohm']==221500 and q['Rscreen_ohm']==1874:
                checks.append(check_spice(model,q))
        payload=[q for q in results if q['Rscreen_ohm']==1874 and q['Rgrid_ohm']==221500]
        assert all(b['plate_W']>a['plate_W'] for a,b in zip(payload,payload[1:]))
        trials.append(dict(line_V=line,kind=mode,common_V=bias,plate_supply_V=p,screen_source_V=s,
             max_plate_W=max(q['plate_W'] for q in results),max_screen_W=max(q['screen_W'] for q in results),
             nominal=payload,results=results))
    assert len(checks)==40 and len(trials)==10
    return dict(release=False,hardware_verified=False,cases=trials,spice=checks,
        hashes={p.name:sha(p) for p in paths},count=sum(len(q['results']) for q in trials),
        scope='One stationary tube at a time. First seven cases hold the earlier initial voltages and use the smaller of 375 V or B_SCREEN minus 6 V. Last three combine an imposed 480 V supply and 375 V screen feed with separate bias examples. These are sensitivities. Do not infer simultaneous voltages, physical dissipation, a safe trip time, hot tolerance, user settings or full-amplifier performance. No screen-monitor branch, rail sag, dynamics, temperature drift or tube spread.')


if __name__=='__main__':
    x=run(Path(sys.argv[1]))
    (E/'socket-dc.json').write_text(json.dumps(x,indent=1,allow_nan=False)+'\n')
    print(x['count'],len(x['spice']),max(z['max_node_error_V'] for z in x['spice']))
    for c in x['cases']:
        print(c['line_V'],c['kind'],[round(z['plate_W'],3) for z in c['nominal']],round(c['max_plate_W'],3))
