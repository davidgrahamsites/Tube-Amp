"""Check the preamp input clamp and the paired reservoir in the complete start deck."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import argparse
import json
from pathlib import Path
from unittest.mock import patch
import numpy as np
import models as m
import check_preamp_start_stress as tap


def modify(net, job):
    if not job.get('control'):
        net = m.reference_loads(net)
        net = net.replace('Dguard guard_anode main DI_US1M',
                          'Dguard guard_anode main DI_US1M\nDspare guard_anode main DI_US1M')
    net = m.pass_stage(net, r=job.get('r',646), vt=job.get('vt',(-2.5,-4.5)),
                       delay=job.get('late',0), lane=job.get('lane','both'),
                       knee=job.get('knee',25.4), parasitic=job.get('stray',1.),
                       bypass=job.get('open',''), extra=job.get('extra',''))
    return tap.instrument(net)


def run(job, path):
    step = job.get('step',50e-6)
    ref = m.source_row(job['line'], job.get('corner',-1), job.get('heater',1.))
    model = m.bank.read_model(path)
    stop = job.get('end',8.)
    original = m.bank.configure
    output = dict(case=job)
    def route(deck, **opts):
        deck = modify(original(deck, **opts), job)
        output['net_sha256'] = sha256(deck.encode()).hexdigest()
        return deck
    command = m.sp.cmd
    def save(line):
        if line.startswith('save i(va)'):
            line += ' i(vmeasure) v(screenreg) v(screenmon) ' + ' '.join('v('+k+')' for k in m.legacy.KEYS)
            line += ' @m.xpre.m1[id] @m.xpre.m2[id] @b.xpre.breg[i] i(vsw) i(vcap) i(vbody) i(vdark) i(vsupply)'
            for suffix in '12':
                if job.get('knee',25.4) and job.get('open')!=suffix:
                    line += f' i(v.xpre.vza{suffix})'
        return command(line)
    eligibility = m.bank.eligibility
    def watch(t, raw, pre, params, request, hz):
        analyze(output, request, stop, hz)
        return eligibility(t,raw,pre,params,request,hz)
    with patch.object(m.bank,'configure',route), patch.object(m.sp,'cmd',save), \
         patch.object(m.bank,'eligibility',watch), patch.object(m.bank,'END',stop):
        r = m.bank.trial((ref, model, m.DATA['params'], False, job.get('leakage',True), step))
    output.update({key:r[key] for key in ('dwell_margin_s','bank_peak_V','peak_winding_A','max_cycle_winding_A')})
    output['charge_screen'] = bool(r['permitted'])
    return output


def analyze(out, request, stop, hz):
    job = out['case']
    t = np.asarray(m.sp.vector('time'))
    assert t[-1] >= stop-1e-8 and np.all(np.diff(t)>0)
    post = t >= request
    time = t[post]-request
    def read(name):
        y = np.asarray(m.sp.vector(name))[post]
        assert np.isfinite(y).all()
        return y
    def v(name):
        return read('v('+name+')')
    def q(key):
        return v('xpre.'+key)
    reg = q('regin')-v('pre')
    ireg = read('@b.xpre.breg[i]')
    src = (q('s')-q('regin'))/job.get('r',646)
    gs = [q('g')-q('mid'),q('g2')-q('s')]
    ds = [q('d')-q('mid'),q('mid')-q('s')]
    ids = [read('@m.xpre.m1[id]'),read('@m.xpre.m2[id]')]
    gate = np.maximum(*map(np.abs,gs))
    bad = np.flatnonzero((np.abs(reg)>40)|(gate>20))
    keep = np.arange(len(reg)) <= (bad[0] if bad.size else len(reg))
    def first(mask):
        k = np.flatnonzero(mask)
        return float(time[k[0]]) if k.size else None
    def stress(x,i):
        power = np.maximum(0,x*i)
        return dict(peak_abs_V=float(max(abs(x[keep]))), peak_abs_A=float(max(abs(i[keep]))),
                    peak_W=float(max(power[keep])),energy_J=float(np.trapezoid(power[keep],time[keep])))
    sw = read('i(vsw)')
    switched = v('screen')-v('aftercut')
    port = read('i(vmeasure)')
    error = max(abs(port-sw-read('i(vcap)')-read('i(vbody)')-read('i(vdark)')))
    assert error < 2e-6, error
    out.update(limits_met=not bool(bad.size),first_violation_s=first(~keep) if not bad.size else float(time[bad[0]]),
               max_abs_Vgs_V=float(max(gate[keep])), regulator=stress(reg,ireg),
               pass_parts=[stress(a,b) for a,b in zip(ds,ids)],cutoff=stress(switched,sw),
               series_feed=stress(q('s')-q('regin'),src),max_port_KCL_A=float(error),
               first_40V_s=first(np.abs(reg)>40), first_20V_gate_s=first(gate>20),
               source_over_100mA_s=float(np.trapezoid((abs(src[keep])>.1).astype(float),time[keep])),
               gate_clamps={},pre_peak_V=float(max(v('pre')[keep])))
    for suffix in '12':
        if job.get('knee',25.4) and suffix != job.get('open'):
            out['gate_clamps'][suffix]=stress(q('gref'+('2' if suffix=='2' else ''))-v('pre'),
                                              read(f'i(v.xpre.vza{suffix})'))
    if not bad.size:
        out.update(pre_end_V=float(v('pre')[-1]), early_end_V=float(v('early')[-1]),
                   t95_s=first(v('pre')>=267.11*.95),max_href_V=float(max(v('href'))),
                   signed_regulator_range_V=[float(min(reg)),float(max(reg))])
    out['raw_screen_peak_V']=float(np.max(m.sp.vector('v(screen)')))

def cases():
    yield dict(line=132, late=.001, knee=0, control=True, end=7.002, step=25e-6)
    yield dict(line=132, late=.001, end=7.015, step=25e-6)
    for line in m.LINES:
        yield dict(line=line, end=14.)
    for lane in ('XREF', 'XREF2', 'both'):
        for delay in (.010, .05, 12.):
            yield dict(line=132, lane=lane, late=delay, end=7.12)
    for failure in ('1','2'):
        yield dict(line=132, late=.05, open=failure, end=7.12)
    for z in (19.,22.,25.4):
        yield dict(line=235.4, late=.05, knee=z, heater=.1, stray=2., end=7.12)
    for extra in ('Rfail D MID .001','Rfail MID S .001'):
        yield dict(line=132, late=.05, extra=extra, end=7.12)
    yield dict(line=132, late=.05, end=7.12, step=12.5e-6)
    yield dict(line=235.4, corner=1, r=714, vt=(-4.5,-2.5), end=14.)
    yield dict(line=198, corner=-1, heater=.1, end=14.)


def single(args):
    i, job, path, scratch, revision = args
    cache = scratch/f'start-{i:02}.json'
    if cache.exists():
        d = json.loads(cache.read_text())
        if d['revision']==revision and d['case']==json.loads(json.dumps(job)):
            return d
    print('start',i,job,flush=True)
    try:
        result = run(job,path)
    except Exception as exc:
        print('failed',i,str(exc)[-330:],m.sp.logs[-3:],flush=True)
        raise
    result['revision'] = revision
    cache.write_text(json.dumps(result,allow_nan=False))
    print('done',i,result['limits_met'], round(result['regulator']['peak_abs_V'],4),
          result.get('pre_end_V'),result['charge_screen'],flush=True)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('us1m',type=Path)
    p.add_argument('scratch',type=Path)
    p.add_argument('--workers',type=int,default=2)
    p.add_argument('--only',nargs='+',type=int)
    a=p.parse_args()
    a.scratch.mkdir(parents=True,exist_ok=True)
    m.bank.read_model(a.us1m)
    inputs = [Path(__file__),Path(m.__file__),Path(m.bank.__file__),Path(m.legacy.__file__),
              m.legacy.HD/'sources/ATL431A_TRANS.LIB',m.bank.REFERENCE]
    ids = {f.name:sha256(f.read_bytes()).hexdigest() for f in inputs+[a.us1m]}
    revision = sha256(json.dumps(ids).encode()).hexdigest()
    args = [(i,j,a.us1m,a.scratch,revision) for i,j in enumerate(cases()) if not a.only or i in a.only]
    if a.workers==1:
        rows=list(map(single,args))
    else:
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            rows=list(pool.map(single,args))
    if a.only:
        return
    assert rows[0]['first_40V_s'] is not None and rows[0]['first_40V_s']<20e-6
    record=dict(scope='Empty banks and cold tubes. Full-rail C29/C30, two arrestors and dual sense loads except the control. Ratings are conditional. No hardware verification.',
                excludes='Reference delay is forced. Generic pass devices, clamps, floating regulator, switch, choke, heater and rectifier. No pass-device thermal or safe operating area qualification.',
                source_sha256=ids, hardware_verified=False,rows=rows)
    (m.OUT/'startup.json').write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
