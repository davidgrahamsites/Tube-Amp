"""Replay falling rails on the 235.4 V supply. Examine the regulator, both gate nodes and the feed.
Use commanded disconnection at the observed instants. No service interval or physical release.
"""
import json
from hashlib import sha256
from pathlib import Path
import sys
import numpy as np
import opening as op
from opening import bias
import models as m

MEASURE=('xpre.g','xpre.mid','xpre.g2','xpre.s','xpre.d','xpre.regin',
         'xpre.gref','xpre.gref2','post_cut','cb506_port')


def instrument(source,backup,diode):
    d=source
    # warm_net.protected already installed both shunts. Remove only for explicit controls.
    assert d.count('VZA1 GREF ZK1 0')==1 and d.count('VZA2 GREF2 ZK2 0')==1
    if not backup:
        for name in ('VZA1','VZA2','DZA1','DZA2'):
            d=m.replace_card(d,name)
    assert d.count('VZA1 GREF ZK1 0')==int(backup)
    if diode:
        assert d.count('.ends PREPASS')==1
        d=d.replace('.ends PREPASS','Vrevd OUT DRETURN 0\nDrevd DRETURN REGIN DI_US1M\n.ends PREPASS')
    return d


def observe(t,w,reserve,when,diode):
    period=t>=bias.FAULT
    z=t[period]
    def grab(name):return w[name][period]
    pre=grab('b_pre')
    delta=grab('cb506_regdiff')
    assert max(abs(grab('xpre.regin')-pre-delta))<.001
    def first(y):
        j=np.flatnonzero(y)
        return None if not len(j) else float(z[j[0]])
    def span(x):return [float(min(x)),float(max(x))]
    def body(x):
        return dict(peak_W=float(max(x)),energy_J=float(np.trapezoid(x,z)))
    def current(i):
        return dict(range_A=span(i),rms_A=float(np.sqrt(np.trapezoid(i**2,z)/(z[-1]-z[0]))),
                    integral_A2s=float(np.trapezoid(i**2,z)))
    gates=[grab('xpre.g')-grab('xpre.mid'),grab('xpre.g2')-grab('xpre.s')]
    feed=grab('cb506_pass')
    cutoff=(grab('cb506_port')-grab('xpre.d'))/100
    def peak40(i):
        hits=np.flatnonzero(abs(i)>40)
        if not hits.size:return None
        k=hits[0]
        return dict(time_s=float(z[k]),pre_V=float(pre[k]),raw_V=float(grab('b_screen')[k]),
                    before_V=float(i[max(0,k-1)]),first_outside_V=float(i[k]))
    result=dict(samples=len(t),trigger_s=bias.FAULT,primary_command_s=when,first_open_s=when+bias.DELAY,
        first_limit=peak40(delta),regulator_V=span(delta),first_reverse_s=first(delta<0),
        gate_V=[span(v) for v in gates],gate_first_over_20_s=[first(abs(v)>20) for v in gates],
        references_V=[span(grab(name)-pre) for name in ('xpre.gref','xpre.gref2')],
        pass_V=[span(grab('xpre.d')-grab('xpre.mid')),span(grab('xpre.mid')-grab('xpre.s'))],
        source_R=current(feed)|body(feed**2*680),drain_R=current(cutoff)|body(cutoff**2*100),
        input_rail_V=span(grab('b_screen')),preamp_V=span(pre),preamp_final_V=float(pre[-1]),
        bias_V=span(grab('bias_grid')),hold_uF=reserve)
    if diode:
        i=grab('xpre.reverseamp')
        result['diode']=current(i)|body(np.maximum(0.,-delta*i))
    return result


def measured(d,end,dt,names,diode):
    # Collect current from a native zero-volt probe. A voltage replica used as a
    # negative control can force the simulator to abandon the requested .ic.
    sp=bias.hold.SP
    sp.load(d)
    try:
        sp.cmd('option itl4=300')
        extra=' i(v.xpre.vrevd)' if diode else ''
        sp.cmd('save '+' '.join('v('+n+')' for n in names)+' i(vline)'+extra)
        sp.cmd(f'tran {dt} {end} 0 {dt}')
        t=np.asarray(sp.vector('time')).copy()
        if len(t)<2 or t[-1]<end-1.e-8:
            raise bias.IncompleteTransient(f'stopped at {t[-1]} s: {sp.logs[-2:]}')
        w={n:np.asarray(sp.vector('v('+n+')')).copy() for n in names}
        if diode:
            w['xpre.reverseamp']=np.asarray(sp.vector('i(v.xpre.vrevd)')).copy()
        return t,w
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def initial(t,w):
    expected=dict(b_main=427.9776131,b_pre=267.11,b_early=237.11,b_screen=425.7383870,bias_out=-43.1562412)
    vals={n:float(w[n][0]) for n in expected}
    error=max(abs(vals[n]-x) for n,x in expected.items())
    ok=bool(t[0]<1e-6 and error<.01)
    z=dict(initial_V=vals,initial_max_error_V=error,initial_match=ok)
    if t[-1]>.8:
        edges=[np.linspace(bias.FAULT-q/10,bias.FAULT-(q-1)/10,5000,endpoint=False) for q in (2,1)]
        means={n:[float(np.interp(grid,t,w[n]).mean()) for grid in edges]
               for n in ('b_main','b_screen','b_pre','b_early','bias_grid','bias_out','cb506_regdiff')}
        good=bool(ok and abs(means['b_pre'][1]-267.11)<.10 and
                  abs(means['b_pre'][0]-means['b_pre'][1])<.05 and
                  means['bias_out'][1]<-30.05 and means['bias_grid'][1]<-30 and
                  3.<means['cb506_regdiff'][1]<20)
        z.update(warm_match=good,means_V=means)
    return z


def bad_start(folder):
    d=op.idle_only(bias.protected((folder/'basis-235.4.cir').read_text(),0.))
    d=instrument(d,True,True)
    d=d.replace('Drevd DRETURN REGIN DI_US1M\n',
                'Drevd DRETURN REGIN DI_US1M\nBirev reverseamp 0 V=I(Vrevd)\n')
    d=d.replace('.end\n','.options reltol=.001\n.end\n')
    d=op.primary(d,'C28 short',.8125,1.,10.)
    names=tuple(dict.fromkeys(bias.SENSE+MEASURE+('xpre.reverseamp',)))
    t,w=bias.hold.traces(d,.002,35e-6,names)
    bias.hold.SP.cmd('remcirc')
    z=initial(t,w)
    z['fixture']=bias.fixture_hash(d)
    z['control']='Prior behavioral current replica, fixed 2 ms test. Initial condition fallback can depend on solver. Reject any incorrect start.'
    return z

def trial(folder,reserve,backup,diode,dt,rel,end):
    command=.812 if reserve else .8125
    d=op.idle_only(bias.protected((folder/'basis-235.4.cir').read_text(),reserve))
    d=instrument(d,backup,diode)
    if rel!=.0005:
        d=d.replace('.end\n',f'.options reltol={rel}\n.end\n')
    d=op.primary(d,'C28 short',command,1.,10.)
    key=dict(held_uF=reserve,gate_backup=backup,diode=diode,step_s=dt,rel=rel,stop=end,
        fixture=bias.fixture_hash(d),source=sha256(Path(__file__).read_bytes()).hexdigest())
    file=folder/('rev-pass-'+sha256(json.dumps(key).encode()).hexdigest()[:15]+'.json')
    if file.exists():
        saved=json.loads(file.read_text())
        assert saved['case']==key
        return saved
    names=tuple(dict.fromkeys(bias.SENSE+MEASURE))
    print('start',reserve,backup,diode,dt,rel,end,flush=True)
    try:
        t,w=measured(d,end,dt,names,diode)
    except bias.IncompleteTransient as error:
        print('incomplete',str(error)[:115],flush=True)
        row=dict(case=key,incomplete=str(error).split(' s:')[0][:80])
    else:
        assert np.all(np.diff(t)>0) and all(np.all(np.isfinite(v)) for v in w.values())
        start=initial(t,w)
        row=dict(case=key,start=start)
        if start['warm_match']:
            report=observe(t,w,reserve,command,diode)
            print('result',report['regulator_V'],report['gate_V'],report['source_R']['peak_W'],flush=True)
            row['observed']=report
        else:
            print('invalid start',start['initial_V'],start['means_V']['b_pre'],flush=True)
            row['rejected']='Initial or prefault mismatch'
    file.write_text(json.dumps(row,allow_nan=False))
    return row


def run(folder):
    trials=[(0.,True,False),(0.,True,True),(8.,True,True),(0.,False,False),(0.,False,True)]
    rows=[trial(folder,*cfg,35e-6,.001,1.8) for cfg in trials]
    rows.extend(trial(folder,*cfg,17.5e-6,.001,1.8) for cfg in trials[1:3])
    rows.extend(trial(folder,*cfg,35e-6,.0005,1.8) for cfg in trials[1:3])
    fail=bad_start(folder)
    report=dict(hardware_verified=False,release=False,replica_control=fail,
        conditions='Idle high-voltage circuit, reduced low-voltage audio network. C28 short at 235.4 V. Apply the observed trip times as inputs. Use 680 ohms in the feed, generic gate shunts and the manufacturer US1M model across the regulator from output to input. No claim after first rating violation.',
        results=rows,dependencies={p.name:sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__),Path(op.__file__),Path(bias.__file__),Path(m.__file__),folder/'us1m']})
    assert all('observed' in r for r in rows[:3]),'Incomplete matched controls'
    (m.OUT/'regulator-reversal.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
