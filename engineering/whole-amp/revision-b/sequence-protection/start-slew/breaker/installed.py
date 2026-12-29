"""Use two actively permitted receivers and the proposed return in the full supply."""
from unittest.mock import patch
import sys,json
import mains
from paired import trial,a
from return_path import adapt
base=mains.adapt
original_gate=a.g.deck.gate

def final(raw,slow):
    d=base(raw,slow)
    old=a.g.receiver(dict(weak=True),True)
    assert d.count(old)==1
    with patch.object(a.g.deck,"gate",original_gate):split=trial.build(trial.chosen(weak=True,failed='',bleed='',cap=6.8,force=False))
    dual=split[split.index('.model EXPIRE'):split.index('CgdB other negb 17p')]+ 'CgdB other negb 17p\nCdsB other 0 51p'
    assert dual in split
    d=d.replace(old,dual).replace('(V(neg)+5.1)','(max(V(neg),V(negb))+5.1)')
    # Include the local return in Vmeasure without changing any node voltage.
    line,=[l for l in d.splitlines() if l.lower().startswith('vmeasure ')]
    assert line.split()[1].lower()=='aftercut',line
    s=adapt(d,'short')
    for lead in ('A','B'):
        s=s.replace('Rreturn'+lead+' aftercut 0','Rreturn'+lead+' '+line.split()[2]+' 0')
    return s

if __name__=='__main__':
    line=int(sys.argv[1])
    with patch.object(mains,'adapt',final):
        out=mains.run(line,10,14)
    dest=a.E/f'installed-{line}.json'
    if sys.argv[-1]=='--save':dest.write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    assert __debug__ and out==json.loads(dest.read_text())
    print(line,out['held_V'],out['normal_permit_V'],out['pre_end_V'],out['limits_met'])
