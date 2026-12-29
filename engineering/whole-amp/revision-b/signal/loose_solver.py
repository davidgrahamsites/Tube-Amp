"""Reproduce a persistent cshunt option in an isolated ngspice process. Diagnostic only."""
import sys
from pathlib import Path
import json
from hashlib import sha256
import loose_options as ac
from loose_options import E


def measure(operations):
    cfg=json.loads((E/'loose-match.json').read_text())['rows'][2]
    leak=cfg['leak_H']
    extra=cfg['high_pF']
    assert extra==1000
    tables=[]
    for option in operations:
        trials=[]
        logs=[]
        for pair in (False,True):
            deck=ac.circuit(leak,extra,pair)
            if option:deck=deck.replace('Vac open',option+'\nVac open')
            trials.append(ac.solve(deck))
            logs.extend([s for s in ac.sp.logs if 'cshunt' in s.lower()])
        first,second=trials
        error={}
        for hz in ac.FREQ:
            gain=ac.by_hand(hz,leak,extra)[3]
            found=second[hz][1]/first[hz][0]
            error[str(hz)]=abs(gain-found)
        tables.append(dict(setting=option or 'none',messages=logs,complex_error=error))
    return tables


def exercise():
    rows=measure(('', '.options cshunt=1e-14', ''))
    first,set_on,remaining=rows
    assert not first['messages'] and max(first['complex_error'].values())<1.e-8
    assert len(set_on['messages'])==2 and set_on['messages']==remaining['messages']
    assert min(remaining['complex_error'].values())>1.e-8
    assert set_on['complex_error']==remaining['complex_error']
    paths=[Path(__file__),Path(ac.__file__),Path(ac.sp.__file__),E/'loose-match.json']
    return dict(release=False,hardware_verified=False,rows=rows,
        hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in paths},
        scope='Software diagnostic in this installed simulator. Only the first clean comparison belongs to the loose reference. Run all loose AC cases before loading the return model. Keep the complete return solver options unchanged.')


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--write'],['--check'])
    r=exercise()
    path=E/'loose-solver.json'
    s=json.dumps(r,allow_nan=False,indent=1)+'\n'
    if sys.argv[1]=='--write':path.write_text(s)
    assert path.read_text()==s
    print('Maximum discrepancies',*[max(v['complex_error'].values()) for v in r['rows']])
