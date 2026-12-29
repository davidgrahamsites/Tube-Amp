"""Read current and voltage at the receiver using the four existing overload decks."""
from transition import ROOT, STUDY, k, net, get, np, json, sys

def run(case, hz):
    p,cf,cg=get('center')
    rec=k.read(STUDY/'evidence'/('center-'+case+'-playing.json'))
    raw=k.variant(net(p,case,'held',rec['trim_ohm'],cg,cf),12500,'active')
    test=rec['rows'][0] if hz==1000 else k.read(STUDY/'evidence'/('center-'+case+'-edge.json'))['simulation']
    assert test['Hz']==hz and test['source_Vpk']==1.35
    raw=raw.replace(k.AC, f'Bpedal pedal 0 V=1.35*min(time*{hz}/2,1)*sin(2*pi*{hz}*time)')
    assert test['deck']==k.fingerprint(raw)
    assert 'RDRV driver8 line8 30' in raw
    ra,rb=[float(next(s for s in raw.splitlines() if s.lower().startswith(prefix+' ')).split()[-1]) for prefix in ('rwl8a','rwl8b')]
    names='driver8 line8 wl8a mid8 wl8b fx_return'.split()
    h=1/(hz*test['steps'])
    end=18/hz
    sp=k.sp
    sp.logs.clear()
    sp.load(raw)
    try:
        sp.cmd('option itl4=300 method=gear')
        sp.cmd('save '+' '.join('v('+x+')' for x in names))
        sp.cmd(f'tran {h:.12g} {end:.12g} 0 {h:.12g}')
        t=np.array(sp.vector('time'))
        assert abs(t[-1]-end)<1e-10 and min(np.diff(t))>0 and max(np.diff(t))<h*1.0001,(t[-1],sp.logs[-5:])
        v={x:np.array(sp.vector('v('+x+')')) for x in names}
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    grid=(17+np.arange(8192)/8192)/hz
    def cycle(x):return np.interp(grid,t,x)
    def rms(x):return float(np.sqrt(np.mean(cycle(x)**2)))
    def peak(x):return float(np.max(abs(x)))
    a=2*abs(np.mean(cycle(v['fx_return'])*np.exp(-2j*np.pi*grid*hz)))
    assert abs(a-test['values']['fx_return']['fund'])<.002
    parts={}
    for r,x,y,z,ohms in [('L920','line8','wl8a','mid8',ra),('L921','mid8','wl8b','fx_return',rb)]:
        i=(v[x]-v[y])/ohms
        parts[r]=dict(peak_V=peak(v[x]-v[z]),peak_A=peak(i),cycle_A_rms=rms(i),copper_W=ohms*rms(i)**2,DCR_ohm=ohms)
    rs=v['driver8']-v['line8']
    return dict(load=case,hz=hz,deck=test['deck'],source=k.sha(ROOT/'stress.py'),JR1_fund_Vpk=float(a),
                parts=parts,series_W=rms(rs)**2/30,series_peak_W=peak(rs)**2/30,
                hardware_verified=False,release=False)

if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--check'],['--save'])
    for hz in (20000,1000):
        for case in k.ENDPOINTS:
            data=run(case,hz)
            print(hz,case,data['series_W'],data['parts']['L921'],flush=True)
            path=ROOT/'evidence'/f'stress-{case}-{hz}.json'
            if sys.argv[1]=='--save':
                path.write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
            else:assert data==k.read(path)

