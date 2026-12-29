"""Include the added series resistor before fitting the trimmer. Isolate board E cache records."""
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
import sys
HERE=Path(__file__).resolve().parent
PREV=HERE.parents[1]/'revision-d/analysis'
sys.path.insert(0,str(PREV))
import pilot_d as pd
from pilot_d import d,common,switched,sha,read
BOARD=HERE.parent/'board/T05_Return.kicad_pcb'
WINDOW=HERE/'evidence/window.json'
SEAL=HERE.parent/'evidence/seal.json'
R17=10000.
ADD=d.b.add
CONFIG=pd.configure
BUILD=d.fixture


# Round the converged D drive voltages to three figures. These hints are released
# after the first DC iteration. Never set initial conditions or bypass the DC solve.
HINTS=""".nodeset v(xfilter.clamp)=7.5 v(xmid.clamp)=7.5 v(xlow.n4200302)=0
.nodeset v(x10a.n4200302)=0 v(x10b.n4200302)=0 v(x11a.n4200302)=0 v(x11b.n4200302)=0 v(x12a.n4200302)=0 v(x12b.n4200302)=0
.nodeset v(signal)=0 v(tip)=0 v(input6)=0 v(invlow)=0 v(low)=0
.nodeset v(dr_cf)=150 v(dr_k1)=1.63 v(dr_k2)=1.36 v(dr_k3)=0.964
.nodeset v(dr_p1)=177 v(dr_p2)=162 v(dr_p3)=150 v(dr_tone)=150"""


def wire(net,branches):
    before='Xmid eqref eqmid eqv 0 eqmid TLV9152'
    after=f'Rmidlimit eqref bias5 {R17:g}\nXmid bias5 eqmid eqv 0 eqmid TLV9152'
    assert net.count(before)==1 and 'bias5' not in net.lower() and 'rmidlimit' not in net.lower()
    assert sum('BIAS5' in k for k in branches)==3 and all('MID_RAW' not in k for k in branches)
    with patch.dict(d.b.PINS,BIAS5='bias5'):
        result=ADD(net.replace(before,after),branches)
    assert result.count(' bias5 ')==5 and result.count('Ceqref eqref 0 47u')==1
    assert result.count(".nodeset v(eqref)=7.5")==1
    assert result.count("\n.end\n")==1
    result=result.replace("\n.end\n","\n"+HINTS+"\n.end\n")
    return result.replace(".nodeset v(eqref)=7.5",".nodeset v(eqref)=7.5 v(bias5)=7.5")


def setup(work,tag):
    cache,stamp,doc,target=CONFIG(work,tag)
    assert cache==work/'t05-e'/tag
    board=read(WINDOW)
    assert board['board']=='T05-E' and board['source'][BOARD.name]==sha(BOARD)
    assert board['source'][d.FIELDS.name]==sha(d.FIELDS) and board['source'][SEAL.name]==sha(SEAL)
    for p in [HERE/'window_e.py',HERE/'model_e.py',*(d.TIMING/x for x in ('matrix.py','stress.py','copper.py'))]:
        assert board['source'][p.name]==sha(p)
    intent=SEAL.parent/'intent.json'
    parts=read(intent)
    assert read(SEAL)['evidence'][intent.name]==sha(intent)
    assert parts['R17']['fields']['China code']=='C47115530' and parts['R17']['value']=='10k' and R17==10000.
    assert parts['R17']['pins']=={'1':'MID_RAW','2':'BIAS5'}
    assert parts['U1']['pins']['5']=='BIAS5' and parts['C2']['pins']['1']=='MID_RAW'
    for key,values in doc['branches_pF'].items():
        assert board['branches_pF'][key]==[['BIAS5' if x=='MID_RAW' else x for x in r]for r in values]
    version={**stamp,**{f'E/{p.name}':sha(p)for p in [Path(__file__),SEAL,WINDOW,BOARD]}}
    return cache,version,board,target


def fixture(work,doc,option,member,model,adjustment):
    assert doc['board']=='T05-E'
    (q,fit,net),pcb=BUILD(work,doc,option,member,model,adjustment)
    assert net.count('Rmidlimit eqref bias5 10000')==1
    assert sum(' bias5 ' in x for x in net.splitlines() if x.startswith('Cpcb'))==3
    pcb.update(strategy='T05-E',R17_ohm=R17,normal_bias_only=True)
    return (q,fit,net),pcb


@contextmanager
def use_e():
    with patch.object(pd,'ROOT','t05-e'),patch.object(pd,'configure',setup), \
         patch.object(d.b,'add',wire),patch.object(d,'fixture',fixture):
        yield


if __name__=='__main__':
    assert __debug__
    work=Path(sys.argv[1])
    with use_e():
        for item in sys.argv[2:]:
            if item!='--check':
                print('pilot_e.py T05-E',item,flush=True)
                pd.run(work,item,'--check' in sys.argv)
