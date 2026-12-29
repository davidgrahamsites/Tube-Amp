"""Read private-free, sealed carrier records. Keep proposal data outside the existing design."""
from hashlib import sha256
from pathlib import Path
import json

D=Path(__file__).resolve().parent
W=D.parent.parent
F=W/'return-carrier/revision-f'
E=F/'analysis/evidence'
T=D.parent/'transition-fix'


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def carrier():
    seal=read(F/'evidence/seal.json')
    pin=F/'evidence/intent.json'
    data=read(pin)
    board=F/'board/T05_Return.kicad_pcb'
    assert digest(pin)==seal['evidence'][pin.name] and digest(board)==seal['files'][board.name]
    for key,pins in dict(J1='FX_LV_GAIN_OUT GND',J2='BENCH_15V GND',J7='BENCH_15V R1_TOP',
            C1='FX_LV_GAIN_OUT ACIN',C2='MID_RAW GND',R1='R1_TOP MID_RAW',R2='MID_RAW GND',
            R17='MID_RAW BIAS5',R3='ACIN DIV',R4='DIV EQMID',R5='DIV SUM_LP',R6='SUM_LP LP_IN',
            C10='EQ_OUT AC_P',C11='GND AC_N',R18='AC_P LINP',R19='AC_N LINN',
            U1='EQ_OUT EQ_OUT LP_IN GND BIAS5 EQMID EQMID BENCH_15V').items():
        assert list(data[key]['pins'].values())==pins.split()
    assert [data['U2']['pins'][str(k)]for k in (2,3,4,5,10,11,12)]=='SDZ FAULTZ GND GND LINP LINN MUTE'.split()
    for key,value in zip(('C1','C2','C10','C11','R18','R19','R17','C21','C24'),
                       ('2.2u','47u','1.5u','1.5u','499','499','10k','100u','100u'),strict=True):
        assert data[key]['value']==value
    assert [data[k]['value']for k in ('U1','U2')]==['TLV9152IDR','TPA3128D2DAPR']
    installed=W/'return-carrier/evidence/installed.json'
    doc=read(installed)
    gain=doc['variants']['f']
    levels=[min(gain['half-all-1']['switching']['5']['levels_Vpk']),gain['half-all-2']['average_cycle720_V']]
    limits=doc['limits_Vpk']
    fits=[]
    windows=read(E/'window.json')
    assert windows['source'][board.name]==digest(board)
    sources=[pin,board,F/'evidence/seal.json',installed,E/'window.json',T/'bleed.json',T/'evidence.json',
             D.parent/'control-rail/evidence.json',D.parent/'evidence/conductor-ledger.csv']
    for n in ('1-refined','2-hold'):
        file=E/f'drive-half-all-{n}.json'
        run=read(file)
        assert doc['sources'][str(file.relative_to(F.parent))]==digest(file)
        assert run['board']=='T05-F'
        fits.append(run['fit'])
        sources.append(file)
    for report in (seal,windows,doc):
        assert not any(report[x]for x in ('operation_authorized','release','hardware_verified'))
    assert not windows['global_coupling_established'] and not windows['actual_stack_confirmed']
    return fits,levels,limits,windows['branches_pF'],sources
