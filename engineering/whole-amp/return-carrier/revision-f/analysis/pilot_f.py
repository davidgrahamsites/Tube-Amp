"""Apply F before the original two-stage calibration. The extra return leg models AC bias only."""
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
import sys
HERE=Path(__file__).resolve().parent
PREV=HERE.parents[1]/'revision-e/analysis'
sys.path.insert(0,str(PREV))
import pilot_e as e
from pilot_e import pd,d,common,switched,sha,read,CONFIG,BUILD,R17
BOARD=HERE.parent/'board/T05_Return.kicad_pcb'
WINDOW=HERE/'evidence/window.json'
SEAL=HERE.parent/'evidence/seal.json'
PAIR=499.
CONTACT=1.
CAP_PF=150.


def wire(net,branches):
    source=e.wire(net,branches)
    original='Requpper eqv eqref 22k'
    assert source.count(original)==1
    change=f'RcontactF eqv top_r1 {CONTACT:g}\nCcontactF eqv top_r1 {CAP_PF:g}p\nRequpper top_r1 eqref 22k'
    c,=[x for x in source.splitlines() if x.startswith('Ceqchip ')]
    r,=[x for x in source.splitlines() if x.startswith('Reqchip ')]
    assert c.split()[:3]==['Ceqchip','eq2_out','signal'] and r.split()[:3]==['Reqchip','signal','0']
    # The negative input has zero AC drive in the established one-sided harness.
    # Both input resistances return to AC ground. This does not model bias or mute.
    pair=[c.replace(' signal ',' ac_p '),f'RinputP ac_p signal {PAIR:.9g}',
          'CinputN 0 ac_n '+c.split()[-1],f'RinputN ac_n ref_n {PAIR:.9g}',
          'RreturnN ref_n 0 '+r.split()[-1]]
    out=source.replace(original,change).replace(c,'\n'.join(pair))
    assert out.replace(change,original).replace('\n'.join(pair),c)==source
    return out


def setup(work,tag):
    cache,stamp,doc,target=CONFIG(work,tag)
    assert cache==work/'t05-f'/tag
    board=read(WINDOW)
    assert board['board']=='T05-F' and board['source'][BOARD.name]==sha(BOARD)
    assert board['source'][d.FIELDS.name]==sha(d.FIELDS) and board['source'][SEAL.name]==sha(SEAL)
    for p in [HERE/'window_f.py',HERE/'model_f.py',*(d.TIMING/x for x in ('matrix.py','stress.py','copper.py'))]:
        assert board['source'][p.name]==sha(p)
    intent=SEAL.parent/'intent.json'
    parts=read(intent)
    assert read(SEAL)['evidence'][intent.name]==sha(intent)
    assert parts['R17']['fields']['China code']=='C47115530' and parts['R17']['value']=='10k' and R17==10000.
    assert parts['R17']['pins']=={'1':'MID_RAW','2':'BIAS5'}
    assert parts['U1']['pins']['5']=='BIAS5' and parts['C2']['pins']['1']=='MID_RAW'
    assert parts['J7']['pins']=={'1':'BENCH_15V','2':'R1_TOP'} and parts['R1']['pins']['1']=='R1_TOP'
    for suffix,cap,ref in [('P','C10','R18'),('N','C11','R19')]:
        assert parts[cap]['pins']['2']=='AC_'+suffix
        assert parts[ref]['pins']=={'1':'AC_'+suffix,'2':'LIN'+suffix}
        assert parts[ref]['value']=='499' and parts[ref]['fields']['China code']=='C2075213'
    for key,values in doc['branches_pF'].items():
        assert board['branches_pF'][key]==[['BIAS5' if x=='MID_RAW' else x for x in r]for r in values]
    version={**stamp,**{f'F/{p.name}':sha(p)for p in [Path(__file__),Path(e.__file__),SEAL,WINDOW,BOARD]}}
    return cache,version,board,target


def fixture(work,doc,option,member,model,adjustment):
    assert doc['board']=='T05-F'
    (q,fit,net),pcb=BUILD(work,doc,option,member,model,adjustment)
    assert net.count('Rmidlimit eqref bias5 10000')==1
    assert sum(' bias5 ' in x for x in net.splitlines() if x.startswith('Cpcb'))==3
    assert net.count('RinputP ac_p signal ')==net.count('RinputN ac_n ref_n ')==1
    assert net.count('RcontactF eqv top_r1 1')==net.count('CcontactF eqv top_r1 150p')==1
    pcb.update(strategy='T05-F',R17_ohm=R17,pair_ohm=PAIR,closed_J7_ohm=CONTACT,open_C_pF=CAP_PF,
               normal_bias_only=True,muted_mode_covered=False,ac_input_reference=True)
    return (q,fit,net),pcb


@contextmanager
def use_f():
    with patch.object(pd,'ROOT','t05-f'),patch.object(pd,'configure',setup), \
         patch.object(d.b,'add',wire),patch.object(d,'fixture',fixture):
        yield


if __name__=='__main__':
    assert __debug__
    work=Path(sys.argv[1])
    with use_f():
        for item in sys.argv[2:]:
            if item!='--check':
                print('pilot_f.py T05-F',item,flush=True)
                pd.run(work,item,'--check' in sys.argv)
