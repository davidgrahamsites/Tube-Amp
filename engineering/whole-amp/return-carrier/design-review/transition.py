"""Controlled playing, overload, recovery and imposed gate action. No physical I/O."""
from pathlib import Path
import sys, json
ROOT = Path(__file__).resolve().parent
STUDY = ROOT.parent/'playing-level'/'sample-fit'
sys.path.insert(0, str(STUDY))
from recipes import get
from circuit import k, net, np

def deck(case):
    p, cf, cg = get('center')
    rec = k.read(STUDY/'evidence'/('center-'+case+'-playing.json'))
    raw = k.variant(net(p,case,'held',rec['trim_ohm'],cg,cf),12500,'active')
    assert k.fingerprint(raw)==rec['deck']
    assert raw.count(k.AC)==1
    # At 4 and 8 ms the carrier envelope changes at the audio zero.
    raw = raw.replace(k.AC, 'Venv env 0 PWL(0 0 1m .1 3.999999m .1 4m 1.35 7.999999m 1.35 8m .1)\n'
              'Bpedal pedal 0 V=v(env)*sin(2*pi*1000*time)')
    for tag in ('','B20'):
        gate = f'Vctl13{tag} cmd13{tag} island13{tag} '
        assert raw.count(gate+'-18\n')==1
        raw = raw.replace(gate+'-18\n',gate+'PWL(0 -18 13.25m -18 13.25005m 0)\n')
        assert f'Rtail13{tag} ret13{tag} 0 0.47' in raw
    return raw


def run(case):
    raw=deck(case)
    h=1/1.2e6
    watch='pedal tip fx_return port low srcp srcn ret13 ret13B20'.lower().split()
    engine=k.sp
    engine.logs.clear()
    engine.load(raw)
    try:
        engine.cmd('option itl4=300 method=gear')
        engine.cmd('save '+' '.join('v('+n+')' for n in watch))
        engine.cmd(f'tran {h:.12g} 0.015 0 {h:.12g}')
        t=np.array(engine.vector('time'))
        assert abs(t[-1]-.015)<1e-11 and min(np.diff(t))>0 and max(np.diff(t))<1.0001*h,(t[-1],engine.logs[-5:])
        u={n:np.array(engine.vector('v('+n+')')) for n in watch}
        assert all(np.all(np.isfinite(y)) for y in u.values())
    finally:
        engine.cmd('destroy all')
        engine.cmd('reset')
    def cycle(n):
        grid=(n-1+np.arange(4096)/4096)/1000
        def amp(x):
            return float(2*abs(np.mean(np.interp(grid,t,x)*np.exp(-2j*np.pi*grid*1000))))
        return {signal:amp(u[signal]) for signal in ('tip','fx_return','low','port')}
    selected={str(n):cycle(n) for n in [4,8,9,10,11,12,13,15]}
    z=selected['4']['fx_return']
    restored=selected['13']['fx_return']
    db=float(20*np.log10(restored/z))
    clamped=t>=.01327
    peak=float(np.max(abs(u['fx_return'][clamped])))
    currents={n:float(np.max(abs(u[n][clamped]))/.47) for n in ('ret13','ret13b20')}
    before=(t>.012)&(t<.01325)
    leak=[float(np.max(abs(u[n][before]))/.47) for n in currents]
    rail=float(7.5-.5*np.max(abs(u['srcp']-u['srcn'])))
    return dict(load=case,deck=k.fingerprint(raw),code=k.sha(Path(__file__)),cycles_Vpk=selected,
                elapsed_s=float(t[-1]),step_limit_s=h,points=len(t),return_dB=db,
                command_s=.01325,observation_s=.01327,muted_peak_V=peak,
                tail_peak_A=currents,pre_peak_A=leak,bridge_room_V=rail,
                hardware_verified=False,release=False)

if __name__=='__main__':
    assert __debug__ and sys.argv[1] in ['--save','--check']
    for case in k.ENDPOINTS:
        data=run(case)
        path=ROOT/'evidence'/('transition-'+case+'.json')
        print(case,data['return_dB'],data['muted_peak_V'],data['tail_peak_A'],data['bridge_room_V'], flush=True)
        if sys.argv[1]=='--save':
            path.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
        else:
            assert data==k.read(path)
