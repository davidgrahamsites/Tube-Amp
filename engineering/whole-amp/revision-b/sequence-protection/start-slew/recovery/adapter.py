"""Transform only the six failed original fixtures and their explicit controls."""
from pathlib import Path
import sys
from decimal import Decimal
import json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import isolated
import deck
import solve
from unittest.mock import patch

ROWS=json.loads(isolated.R.read_text())
JOBS=list(isolated.jobs())
BASE=deck.build

def source(i):
    assert ROWS[i]['case']==JOBS[i][1]
    return BASE(ROWS[i]['case'])

def fold(d):
    target='Rwire a1 k1 .01'
    if target not in d.splitlines():return d
    refs=[x for x in d.splitlines() if 'a1' in x.lower().split() and not x.startswith('*')]
    old=[x for x in refs if x.startswith('Rsink1 control a1 ')][0]
    assert refs==[old,target],refs
    value=Decimal(old.split()[-1])+Decimal('.01')
    assert d.count(old+'\n'+target+'\n')==1
    return d.replace(old+'\n'+target+'\n',f'Rsink1 control k1 {value}\n')

def route(i,options=''):
    d=source(i)
    if i in (10,16,22,28,34,40,46,52):
        d=fold(d)
    if options=='cccs':
        options=''
        for n in 'KR':
            d=deck.swap(d,f'B_{n} {n} A I=-I(E_{n})',f'F_{n} {n} A E_{n} -1')
    if options=='helper':
        options=''
        src,=[line for line in d.splitlines() if line.startswith('Bcut ')]
        d=deck.swap(d,src,'Edrop gate_offset 0 sense aftercut 1\n'+src.replace('V(sense,aftercut)','V(gate_offset)'))
    if options:d=d.replace(' itl4=100',' itl4=100 '+options)
    return d

def trial(i,step,options=''):
    d=route(i,options)
    try:
        with patch.object(deck,'build',lambda p:d):
            return solve.solve(ROWS[i]['case'],step*1e-6)
    except AssertionError as exc:
        if 'timestep too small' not in str(exc).lower():raise
        return dict(incomplete=True,diagnostic=str(exc).split('stderr doAnalyses: TRAN: ')[-1].split("', 'stderr tran")[0].strip())

if __name__=='__main__':
    for key in sys.argv[2:]:
        i=int(key)
        r=trial(i,1,sys.argv[1])
        print(i,r.get('input_A'),r.get('diagnostic'),r.get('opening_us'),flush=True)
