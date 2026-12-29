"""Build the T05-A heat input contract. Run with Python 3 and no optimization."""
import json
from pathlib import Path
import basis
import support as s
from math import fsum

DEST=basis.HERE/'evidence'/'inputs.json'
DYNAMIC=('U2','C17','C18','L1','L2')


def roles(pin):
    def role(ref):
        if pin[ref]['pad_only']:return 'pad or hole only'
        if ref in DYNAMIC:return 'allocate separately'
        if ref=='U1':return 'rail input less net output'
        if ref.startswith('R'):return 'calculated resistance heat or ideal open'
        if ref in ('C2','C21','C24'):return 'leakage trial only'
        if ref in ('C13','C14','C15','C16'):return 'bootstrap loss unresolved'
        if ref in ['C1',*['C'+str(i)for i in range(4,12)]]:return 'ideal signal capacitor'
        return 'bypass loss unresolved'
    return {r:role(r)for r in pin}


def dynamic(d):
    cu=d['choke']['dcr_mohm']
    alpha=.00393
    dcr=[cu[k]*1e-3*(1+alpha*(t-cu['reference_C']))for k,t in
         [('minimum',25),('typical',25),('maximum',85)]]
    sw=[r*1.e-3 for r in d['chip']['model']['switch_trials_mohm']]
    esr=d['spec']['output_caps']['sensitivity_ESR_ohm']
    ripple=d['ripple']['matched']
    for a,test in zip(dcr,['room','WE6.5','hot'],strict=True):
        vals=[row['choke_mohm']for row in ripple if row['test']==test]
        assert len(vals)==3
        for v in vals:s.close(a*1e3,v)
    i=next(r['exact']['leg_rms_A']for r in ripple if r['test']=='WE6.5'and r['Hz']==400000)
    base=s.bd(d,15)[0]*15
    idle=dict(switch_pair_W=2*i*i*sw[0],choke_pair_W=2*i*i*dcr[1],cap_pair_W=2*i*i*esr[1])
    residual=base-fsum(idle.values())
    assert residual>0
    example=dict(bundle_W=base,leg_Arms=i,frequency_Hz=400000,**idle,residual_W=residual,
        U2_W=residual+idle['switch_pair_W'])
    high=d['caps']['stress']['by_audio_Hz']['20000']['combined_Arms']
    amps=high['combined_Arms']
    cap=dict(case=high['case'],frequency_Hz=high['carrier_Hz'],leg_Arms=amps,
             W_each=[amps**2*r for r in esr])
    extra=d['spec']['unknown_loss']
    sums=[2*l+u for l,u in zip(extra['choke_excess_W_each'],extra['chip_excess_W'],strict=True)]
    s.close(sums[-1],d['mode']['loss_sensitivity_W'])
    return dict(C17_C18_ESR_ohm=esr,L1_L2_DCR_ohm=dcr,L1_L2_C=[25,25,85],Cu_alpha_per_K=alpha,
        switch_R_ohm_per_leg=sw,bulk_impedance_100kHz_ohm=d['spec']['wet_caps']['C21_C24']['impedance_100kHz_ohm'],
        idle_example=example,cap_example=cap,unknown_loss=extra,paired_excess_W=sums)


def build():
    sources=[*basis.FILES.values(),*basis.BASIS,Path(__file__).resolve(),
        Path(s.__file__).resolve(),Path(basis.__file__).resolve()]
    digest=basis.fingerprints(sources)
    d=basis.load()
    spec=d['spec']
    rows={r['case']:r for r in d['audio']['cases']}
    by_case={k:s.scenario(d,row)for k,row in rows.items()}
    assert len(by_case)==len(d['audio']['values']['loads'])==54
    for a in d['audio']['values']['loads']:s.close(a['filter_A'],by_case[a['name']]['filter_A'])
    selections={'idle':(None,False),'signal':(rows[spec['signal_case']],False),
                'stress':(rows[spec['stress_case']],True)}
    def cases(v):
        return {k:s.scenario(d,row,stress,v)for k,(row,stress)in selections.items()}
    rail=d['control']['control']['assumptions']['rail_V']
    contacts={f'{label}_J4_{int(e)}_J5_{int(p)}':s.controls(d,15,high,e,p)
          for label,high in [('nominal',False),('stress',True)]for e in [False,True]for p in [False,True]}
    fault=s.controls(d,15,fault=True)
    assert digest==basis.fingerprints(sources)
    return dict(schema='T05-A.heat-inputs.v1',status=spec['status'],hardware_verified=False,release=False,
       cases=cases(15.),by_case=by_case,rail_sensitivity={str(v):cases(v)for v in rail},
       dynamic=dynamic(d),roles=roles(d['pin']),dynamic_refs=list(DYNAMIC),
       controls_only=contacts,fault_low_control_only=fault,
       counting=[
        'Use one case. support_W includes U1, resistors and estimated leakage. Add U2_pin_W once on U2.',
        'support_rail_A includes filter_A, controls and bulk leakage. J1 imports AC. Dry contact heat is external.',
        'Take one right-off U2_idle_bundle_W. Remove assumed idle switch, L, C and any other modeled idle costs covered before adding their full case heat. Reject negative residuals.',
        'U2_AVCC_reserve_W is optional if pin 17 was excluded from Table 3. Never duplicate it.',
        'Do not stack unmodeled_reserve_W with a split allowance or count resolved losses again.',
        'No J3 winding, protection, external gain, load, wiring, board copper or fixture heat is allocated here.',
        'A zero may be a placeholder. See roles and index.html. No startup or shutdown wattage.'],
       source_sha256_relative_to_whole_amp=digest)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run with checks enabled')
    data=build()
    payload=json.dumps(data,indent=2,allow_nan=False)+'\n'
    temp=DEST.with_suffix('.tmp')
    temp.write_text(payload,encoding='utf-8')
    assert basis.read(temp)==data
    temp.replace(DEST)
    print(DEST,len(data['by_case']),'fitted cases,',len(data['roles']),'references')
    print(data['dynamic']['idle_example'],data['dynamic']['cap_example'])
