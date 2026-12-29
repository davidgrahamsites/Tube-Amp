"""Compare the original PREPASS wiring with the local formulation using ngspice controls."""
from simulate import boot, sp, np, E, LINES, patch, json, sys

CASES = {'bypass': 'bypass=1 chgtol=1e-14 itl4=250',
         '5n': 'bypass=0 chgtol=1e-13 abstol=5n itl4=250',
         '20n': 'bypass=0 chgtol=1e-13 abstol=20n itl4=250'}


def solve(line, mode):
    insert, cmd = boot.insert, sp.cmd
    measure = {}

    def alternate(before, params, cold=False):
        d = insert(before, params, cold)
        if cold:
            line = 'bypass=0 chgtol=1e-13'
            assert d.count(line) == 1
            d = d.replace(line, CASES[mode])
        return d

    def save(s):
        if s.startswith('save i(va)'):
            s += ' v(memoryp) v(pthreshold) v(bypass) v(xpre.adj) v(trackp) v(gate) v(control) v(aftercut) v(sense)'
        value = cmd(s)
        if s.startswith('tran '):
            time = np.asarray(sp.vector('time'))
            def v(n):
                return np.asarray(sp.vector('v('+n+')'))
            valid = (time > 13.99984) & (v('pwindow')>.5)
            assert time[-1]==14 and np.min(np.diff(time))>0
            measure.update(min_step_s=np.min(np.diff(time)),samples=len(time),
                headroom_V=float(min(v('pthreshold')[valid]-v('difference')[valid])))
        return value

    with patch.object(boot,'insert',alternate),patch.object(sp,'cmd',save):
        result=boot.simulate(line,LINES[line],11,'smooth')
    return dict(mode=mode, line_V=line, **measure, result=result)


if __name__=='__main__':
    assert __debug__
    line, mode = int(sys.argv[1]),sys.argv[2]
    r = solve(line,mode)
    p = E / f'original-{line}-{mode}.json'
    if sys.argv[3:]==['--save']:
        p.write_text(json.dumps(r,indent=1,allow_nan=False)+'\n')
    assert json.loads(p.read_text())==r
    print(r['line_V'],mode,r['headroom_V'])
