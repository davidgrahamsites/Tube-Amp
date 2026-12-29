"""Replay the verified F board signal for a continuous 20 kHz tone on the same ideal rails."""
from pathlib import Path
from unittest.mock import patch
from contextlib import contextmanager
import sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
E=HERE/'evidence'
DRIVEN=HERE.parents[2]/'revision-b/driven'
sys.path.insert(0,str(DRIVEN))
import analog
from analog import fit,sha,read,h
BASE=analog.isolate
DIR='board-pulses'
STEPS=2400
COUNT=720
PAIR={'half-all':('heavier','lighter'),'catalog-drawn':('masked','bare')}


def select(work,tag,member):
    assert member in (1,2) and HERE.parents[4] not in work.resolve().parents
    model=PAIR[tag][member-1]
    label=f'{tag}-{model}-{member}'
    folder=work/'t05-f'/tag
    route=folder/DIR/label
    return route,label,folder


def load(address):
    meta=read(address.with_suffix('.json'))
    deck=address.with_suffix('.cir').read_text()
    assert meta['fixture']==h.rm.fixture_hash(deck) and meta['fit']['transient']==meta['fixture']
    assert meta['pcb']['strategy']=='T05-F' and meta['pcb']['R17_ohm']==10000.
    assert not any(meta[k]for k in ('release','hardware_verified','operation_authorized'))
    assert meta['pcb']['pair_ohm']==499 and meta['pcb']['closed_J7_ohm']==1
    assert meta['pcb']['open_C_pF']==150 and meta['pcb']['ac_input_reference'] and not meta['pcb']['muted_mode_covered']
    for p in [HERE/'pilot_f.py',E/'window.json',HERE.parent/'board/T05_Return.kicad_pcb',HERE.parent/'evidence/seal.json']:
        assert meta['code']['F/'+p.name]==sha(p)
    settings=read(E/'normal-bias.json')
    solved,=[v for v in settings['checks']if v['fixture']==meta['fixture']]
    assert solved['trim_ohm']==meta['fit']['trim_ohm'] and solved['model']==meta['pcb']['model']
    src=address.with_suffix('.npz')
    assert sha(src)==meta['trace']
    with np.load(src,allow_pickle=False)as data:raw={k:data[k]for k in data.files}
    t=raw.pop('t')
    assert t[0]==0. and abs(t[-1]-.0009)<1.e-10 and np.all(np.diff(t)>0)
    assert all(v.shape==t.shape and np.isfinite(v).all() for v in raw.values())
    return meta,deck,t,raw


def isolate(deck):
    case=BASE(deck)
    hints=read(E/'normal-bias.json')['initial_guess']
    assert deck.count(hints)==1 and 'Rmidlimit eqref bias5 10000' in case
    for key in ['RcontactF eqv top_r1 1','CcontactF eqv top_r1 150p','RinputP ac_p signal 499','RinputN ac_n ref_n 499']:
        assert case.count(key)==1,key
    # Only the three upstream amplifiers are still present.
    a,_,b,_,_=hints.splitlines()
    assert 'xfilter.clamp' in a and 'xlow.n4200302' in a and 'signal' in b
    return case.replace('\n.end\n','\n'+a+'\n'+b+'\n.end\n')


@contextmanager
def board(tag,member,label):
    code={**analog.CODES,**{p.name:sha(p)for p in [Path(__file__),HERE/'pilot_f.py',E/'normal-bias.json',E/'window.json']}}
    with patch.multiple(fit,load=load,DIR=DIR,NAMES={member:label}),patch.multiple(analog,isolate=isolate,CODES=code):
        yield


def check(work,tag,member,count,verify):
    route,label,folder=select(work,tag,member)
    with board(tag,member,label):
        analog.simulate(folder,member,STEPS,count,verify)
        doc,t,v=analog.read_source(folder,label,STEPS,count)
        assert doc['initial_abs_V']<.0005 and doc['tail_abs_V']<.0005
        assert np.max(abs(v))<14. and len(t)>count*STEPS
        print('long_f.py verified',label,count,doc['initial_abs_V'],doc['tail_abs_V'],flush=True)


if __name__=='__main__':
    assert __debug__
    for value in sys.argv[2:]:
        if value!='--check':
            key,u,c=value.split(':')
            check(Path(sys.argv[1]),key,int(u),int(c),'--check'in sys.argv)
