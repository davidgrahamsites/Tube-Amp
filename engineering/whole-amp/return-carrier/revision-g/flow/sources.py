"""T05-G supply ledger. Keep the 15 V bridge waveform distinct from the separate DC boundary."""
from pathlib import Path
from hashlib import sha256
from math import isclose,fsum
from collections import defaultdict
import csv,json,sys
import numpy as np

HERE=Path(__file__).resolve().parent
E=HERE/'evidence'
G=HERE.parent
D=G.parent
W=D.parent
L=W/'revision-b-layout'
R=W/'revision-b'
PCB=G/'board/T05_Return.kicad_pcb'
BASIS=R/'return-safing/evidence/feed.csv'
CASE='thin-bound-low-424-C20-stress-equal'
FLOAD=D/'revision-f/analysis/evidence/board-loads.json'
TRANS=G/'transitions/evidence/summary.json'
ID=G/'evidence/identity.json'
OFF=dict(hold=True,hardware_verified=False,release=False,operation_authorized=False)
def sha(p):return sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())


def write(path,d,check):
    raw=json.dumps(d,allow_nan=False,indent=1,sort_keys=True)+'\n'
    if check:assert path.read_text()==raw,path
    else:path.write_text(raw)


def load():
    assert sha(PCB)==read(G/'evidence/geometry.json')['board_sha256']
    scenario=read(TRANS)
    active,=[s for s in scenario['static']if s['led']=='four'and s['hot_factor']==5 and
            not s['right_on']and s['play_floor_met']and s['case']==CASE]
    assert active['VP_V']==14.25 and active['J2_V']==14.5
    prior=read(FLOAD)['results'][CASE]
    with BASIS.open()as stream:reference,=[r for r in csv.DictReader(stream)if r['key']==CASE]
    return active,prior,reference,scenario['LED']['proposed']


def ledger():
    x,prior,ref,led=load()
    assert prior['stress']and prior['feed']=='C20'and prior['frequency_khz']==424
    assert isclose(prior['active_15V_A'],float(ref['old_board_A']))
    v=x['VP_V']
    u=x['J2_V']
    inp=x['J2_mA']*1e-3
    vp=x['VP_mA']*1e-3
    # Preserve the noncoincident allowances of the two-delay supply comparison.
    counts=dict(bridge=.01825,field=float(ref['field_W'])/v,analog=float(ref['analog_A']),
        divider=float(ref['divider_15_A']),bulk=330e-6*x['hot_factor'],
        VP_sense=v/339570,PARK=v/85536,logic=1.2689465601536882e-3,
        drive=v/.99*(3/102000+1/100000)+24.e-6,reference=v/2484900,comparators=50.e-6,
        LED=led['Imax_mA']*.001)
    assert abs(fsum(counts.values())-vp)<1.e-12,(counts,vp,fsum(counts.values()))
    before=dict(switch_iq=.000612,raw_trip=u/(349800*.99),switch_divider=u/494010+.2e-6,
        VA=.005+13.e-6+u/((1e6/1.5+1e4)*.99)+2*u/99000)
    assert abs(vp+fsum(before.values())-inp)<1.e-12
    va=u-1.-before['VA']*998/3
    assert va>10
    return dict(trial=x,feed_A=counts,raw_A=before,VA_V=va,J2_A=inp,VP_A=vp,J2_V=u,VP_V=v,
        operating_case=CASE,wave_sha256=prior['trace'],transfer_W=prior['off_board_and_storage_W'],
        waveform_rail_V=15.,legacy_input_A=prior['active_15V_A'],
        files={str(p.relative_to(W)):sha(p) for p in (PCB,TRANS,FLOAD,BASIS,ID,Path(__file__))},**OFF)


def pulse(work):
    # Read the saved pulse once. Do not solve another switching circuit.
    sys.path.insert(0,str(D/'current'))
    import excitation as ex
    m,_,code,delivered=ex.record(work,'bound-low',424)
    _,f,_,_=load()
    assert code==f['trace'] and abs(delivered-f['receiving_port_W'])<1.e-9
    assert m.shape==(7,7)and abs(m[6,6]-1)<1.e-9
    return m


def assign(q,m):
    src=q['feed_A']
    a=q['raw_A']
    u,v,va=q['J2_V'],q['VP_V'],q['VA_V']
    _,prior,ref,led=load()
    prev=prior['parts_W']
    w=defaultdict(float)
    def split(names,watts):
        refs=names.split()
        for r in refs:w[r]+=watts/len(refs)
    def resistors(ordinals,values,watts):
        for i,z in zip(ordinals,values,strict=True):w['R'+str(i)]+=watts*z/sum(values)
    # The saved F winding load supplies the RLC loss estimates and the off-board work.
    for r in ('L1','L2','C17','C18'):
        w[r]=prev[r]
    w['U2']=v*sum(src[k]for k in ('bridge','field','analog'))-sum(w.values())-q['transfer_W']
    assert .3<w['U2']<.8
    # Include switch path loss and controller current. The 250 mV path allowance is a bound.
    w['U5']=(u-v)*q['VP_A']+u*a['switch_iq']
    resistors([30,31,32,33,34,36,37],[100]*4+[33]*3,u*a['switch_divider'])
    resistors([149,150,151,152,153,111],[100,100,100,33,6.8,10],u*a['raw_trip'])
    split('C21 C24 C27 C28',v*src['bulk'])
    resistors([200,201,202,203,208],[100,100,100,33,10],v*src['VP_sense'])
    split('R175 R176 R177 R178',v*src['PARK'])
    resistors([210,211,212,213],[2000,250,250,10],v*src['reference'])
    w['U11']=v*src['comparators']
    # Allocate the drive reserve to the four pull paths. This intentionally sums alternatives.
    split('R8 R9 R11 R14',v*src['drive'])
    split('R1 R2',v*src['divider'])
    # Use a common forward drop assumption. Keep each four-way branch and the SET string separate.
    j=src['LED']
    iset=10e-6
    rset=(33_000,5100)
    rdiff=66.75*(j-iset)
    resistors([188,190],rset,iset**2*sum(rset))
    split('R166 R167 R189 R191',(j-iset)*rdiff)
    split('R158 R159 R160 R161 R162 R163 R164 R165',j*j*550)
    vf=1.5
    bypass=vf/100_000
    split('R154 R155 R156 R157',4*vf*bypass)
    split('K1 K2 K3 K4',4*vf*(j-bypass))
    # The transistor pair drop and control device loss share the residual budget.
    split('Q1 Q6',j*.10)
    w['U10']=j*(v-4*vf-550*j-.10)-iset**2*sum(rset)-(j-iset)*rdiff
    assert w['U10']>0 and 4*vf+550*j<v
    # Use the held-rail budget at the three resistor strings. Keep spare load localized.
    cap=a['VA']
    w['D2']=cap*1.
    split('R102 R103 R104 R105 R107 R108',cap*cap*998/3)
    side=va*cap
    for r in ('R3','R4','R5','R6','C2','R18','R19'):
        w[r]=prev.get(r,0.)
        side-=w[r]
    op=float(ref['u1_15_A'])
    w['U1']=op*va
    w['R183']=w['R184']=va*u/99000
    split('U3 U4 U7',va*13e-6)
    spare=side-va*(op+2*u/99000+13e-6)
    assert spare>0
    split('C100 C101 C102 C103 C104',spare)
    # Seven supervisors, nine gates and external pull paths share the 3.4 V load allowance.
    logic=src['logic']
    w['R121']=logic*logic*5100
    w['U12']=logic*(v-logic*5100-3.4)
    distribution=logic_loads(logic)
    for r,current in distribution.items():w[r]+=current*3.4
    parts=read(ID)['components']
    assert not set(w)-set(parts)and min(w.values())>=0
    target=u*q['J2_A']-q['transfer_W']
    assert abs(sum(w.values())-target)<1.e-10,(sum(w.values()),target)
    return dict(parts_W=dict(w),source_W=u*q['J2_A'],pre_copper_W=target,
        inferred_U2_W=w['U2'],VA_assigned_spare_W=spare,V3_loads_A=distribution,filter_A=op,
        winding_rms_A=float(m[2,2]**.5),leg_rms_A=[float(m[i,i]**.5) for i in (0,1)],
        selected_bypass_rms_A=float((m[5,5]-m[5,6]**2)**.5),
        LED_V_each=vf,SET_A=iset,sink_pair_V=.10,VA_diode_V=1.,V3_model_V=3.4)


def logic_loads(total):
    groups=[
        ('U13 U14 U15 U16 U23 U24 U25',7*(6.e-6+1.7e-6)+7*3.4/70000),
        ('R168 R169 R170 R171 R172 R173 R174',7*3.4/99000),
        ('R123 R124 R125',3*3.4/(105100*.99)),
        ('R109 R110',3.4/(28800*.99))]
    groups.append(('U17 U18 U19 U20 U21 U22 U26 U27 U28',total-sum(x for _,x in groups)))
    assert min(i for _,i in groups)>0
    return {r:v/len(names.split())for names,v in groups for r in names.split()}


if __name__=='__main__':
    assert __debug__
    data=ledger()
    m=pulse(Path(sys.argv[1]))
    data.update(assign(data,m),moments=m.tolist())
    write(E/'sources.json',data,'--check'in sys.argv)
    print('sources.py',data['source_W'],data['pre_copper_W'],data['winding_rms_A'],data['inferred_U2_W'])
