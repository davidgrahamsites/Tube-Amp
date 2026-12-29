"""Balance component heat and copper separately. Reject any negative idle allocation."""
from pathlib import Path
from functools import lru_cache
from dataclasses import dataclass
import json,sys
import numpy as np
import material as mat
from material import HERE,E,read,sha
sys.path.insert(0,str(HERE.parent/'heat-inputs'))
import basis,support
import excitation as ex
import loss_map as lm

RAW=HERE.parent/'heat-inputs/evidence/inputs.json'
CONFIG=read(RAW)
D=basis.load()
EXTRAS=CONFIG['dynamic']['unknown_loss']
CODES=('idle','choke:1','choke:2','cross:3','cross:4','bound-low','bound-high')
KHZ=(376,400,424)


def paths():
    src=[RAW,Path(__file__),ex.RE/'driven.json',ex.RE/'fitted-switching.json',ex.RE/'choke-fitted.json',
         ex.RE/'pair-cross.json',Path(ex.__file__),Path(lm.__file__),Path(basis.__file__),Path(support.__file__),
         Path(ex.exact.__file__),Path(ex.ripple.__file__)]
    return {str(p.relative_to(HERE.parents[1])):sha(p)for p in src}


@lru_cache(maxsize=12)
def at_rest(frequency,stress):
    switch=.135 if stress else .11
    choke=.0172624375 if stress else .012745625
    # The 6.5 uH balanced 50% drive sets a reference allocation. It has zero winding current.
    return ex.idle(frequency,choke,switch,6.5e-6,680.e-9),switch,choke


def copper(reader,matrices):
    out={name:float(np.sum(reader.items[name].r*z))for name,z in matrices.items()}
    assert min(out.values())>=0
    return out


def total_lc(m,switch,choke,esr):
    return dict(U2=switch*(m[0,0]+m[1,1]),L1=m[0,0]*choke,L2=m[1,1]*choke,
                C17=m[3,3]*esr,C18=m[4,4]*esr)


@dataclass
class Record:
    name:str
    detail:dict
    matrices:dict

    def tiles(self,reader):
        sheet,individual,miss=reader.apply(self.matrices)
        for net,x in individual.items():
            assert abs(x-self.detail['copper_by_net_W'][net])<1.e-10,net
        assert abs(sheet[:,4].sum()-self.detail['copper_W'])<1.e-9
        return sheet


def allocate(reader,code,f,trace,feed,stress):
    calm,rs,rl=at_rest(f,stress)
    if code=='idle':
        m,circuit,traceid,delivered=calm,None,None,0.
        switch,choke=rs,rl
    else:
        m,circuit,traceid,delivered=trace
        q=circuit['request']
        switch,choke=q['switch_ohm'],q['choke_ohm']
    side=support.scenario(D,circuit,stress)
    esr=CONFIG['dynamic']['C17_C18_ESR_ohm'][2 if stress else 1]
    ref=total_lc(calm,rs,rl,esr)
    # Use the same reference loss allocation for each assumed bypass path, including its AC copper.
    # Set the static voltage drop to zero only for removing the AC term covered by the idle estimate.
    zero_bus=calm.copy()
    q=np.eye(len(calm))
    q[5,-1]=-calm[5,-1]
    zero_bus=q@calm@q.T
    ref_mats=lm.branch(zero_bus,feed,0.,0.,0.)
    idle_ac=sum(copper(reader,ref_mats).values())
    rem=side['U2_idle_bundle_W']-sum(ref.values())-idle_ac
    assert rem>0
    shown=total_lc(m,switch,choke,esr)
    parts=side['support_W'].copy()
    for k,v in shown.items():
        assert parts[k]==0.
        parts[k]=float(v)
    allowance=2 if stress and code!='idle'else 0
    core=EXTRAS['choke_excess_W_each'][allowance]
    unknown=EXTRAS['chip_excess_W'][allowance]
    parts['L1']+=core
    parts['L2']+=core
    avcc=side['U2_AVCC_reserve_W'] if stress else 0.
    parts['U2']+=float(rem)+side['U2_pin_W']+unknown+avcc
    # RLC trunk current is sampled at the two switch sources. Add only terms outside those sources.
    # Remove the fitted copper already in the deck before using the distributed DC network.
    embedded=0.
    if circuit and 'copper'in circuit['request']:
        x=circuit['request']['copper']
        embedded=x['actual_before_ohm']*(m[0,0]+m[1,1])+x['actual_pair_ohm']*m[2,2]
    # Feed pull and leakage currents through the package ends on the plane as a small load estimate.
    # Keep the op amp and its divider together at U1. The static current and copper close by iteration.
    top=side['support_rail_A']-side['filter_A']
    op=side['filter_A']
    cap=shown['C17']+shown['C18']
    static0=top+(rem+2*core+unknown+cap-embedded)/15
    sub=lm.steady(reader,side,circuit)
    cu=0.
    for _ in range(6):
        series=lm.branch(m,feed,static0+cu/15,op,avcc/15)
        mats={**sub,**series}
        per_net=copper(reader,mats)
        old,cu=cu,sum(per_net.values())
    assert abs(cu-old)<1.e-11 and len(parts)==59 and min(parts.values())>=0
    heat=float(sum(parts.values())+cu)
    supply=float(m[5,-1]+static0+op+(avcc+cu)/15)
    outside=float(m[5,-1]*15-shown['U2']-shown['L1']-shown['L2']-embedded)
    residual=15*supply+side['J1_import_W']-side['external_contacts_W']-outside-heat
    assert abs(residual)<1.e-8 and outside>=-1.e-7,(code,residual,outside)
    assert min(cu,heat,supply)>0.
    if code=='idle':assert abs(heat-(.285+side['support_total_W']+side['U2_pin_W']+avcc))<.0001
    record=dict(code=code,frequency_khz=f,feed=feed,stress=stress,foil=reader.mode,trace=traceid,
        parts_W=parts,copper_by_net_W=per_net,copper_W=cu,total_board_W=heat,active_15V_A=supply,
        idle_switch_and_LC_W=ref,idle_AC_copper_W=idle_ac,remaining_idle_W=rem,U2_pin_W=side['U2_pin_W'],
        added_AVCC_W=avcc,additional_unknown_W=2*core+unknown,copper_in_deck_W=embedded,
        C_ESR_ohm=esr,switch_ohm=switch,choke_ohm=choke,excess_W_each=core,
        feed_rms_A=float((m[5,5]-m[5,-1]**2)**.5),off_board_and_storage_W=outside,
        receiving_port_W=delivered,import_W=side['J1_import_W'],contacts_W=side['external_contacts_W'],
        residual_W=float(residual),unassigned_nets=sorted(reader.items.keys()-mats.keys()))
    key=f"{reader.mode}-{code.replace(':','-')}-{f}-{feed}-"+('stress' if stress else 'base')
    return Record(key,record,mats)


def sweep(work,reader,codes):
    for name in codes:
        for khz in KHZ:
            trace=ex.record(work,name,khz)if name!='idle'else None
            for stress in (False,True):
                for feed in ex.MODES:yield allocate(reader,name,khz,trace,feed,stress)


def run(work,check,partial):
    data={}
    files={}
    for thin in [False,True]:
        reader=lm.Reader(work,thin)
        files.update(reader.files)
        items=list(sweep(work,reader,CODES[:5]if partial else CODES))
        for row in items:
            assert row.name not in data
            data[row.name]=row.detail
        high=max(items,key=lambda z:z.detail['total_board_W'])
        high.tiles(reader)
        print('heat_load.py',len(items),high.name,high.detail['total_board_W'],high.detail['copper_W'],flush=True)
    if partial:return
    assert len(data)==252
    doc=dict(inputs=paths(),electrical=files,results=data,release=False,hardware_verified=False)
    p=E/'board-loads.json'
    if check:assert read(p)==json.loads(json.dumps(doc,allow_nan=False))
    else:p.write_text(json.dumps(doc,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]),'--check'in sys.argv,'--pilot'in sys.argv)
