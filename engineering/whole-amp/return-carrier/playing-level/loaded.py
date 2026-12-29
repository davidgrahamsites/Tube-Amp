"""Insert the sealed K circuit at the two ports of the retained loaded F simulation."""
from bench import *
paths=sys.path[:]
try:
    sys.path.insert(0,str(HERE.parent/'feedback-response'))
    import bind
finally:
    sys.path[:]=paths
assert bind.__file__==str(HERE.parent/'feedback-response/bind.py')
h=bind.h
F=HERE.parent/'revision-f/analysis/evidence/normal-bias.json'
MAIN=WHOLE/'revision-b-layout/cad/main/Main_B.kicad_pcb'
REVERB=WHOLE/'revision-b-layout/cad/reverb/Reverb_B.kicad_pcb'
ENDPOINTS=('heavier','lighter')
RF=38200.
RG=5760.
INDEX={'R3':0,'R4':1,'R5':2,'R6':3,'C1':4,'RLINP':7,'RLINN':7,'C10':8,'C11':8}


def source(member):
    model=ENDPOINTS[member]
    stem=MODEL/f't05-f/half-all/board-pulses/half-all-{model}-{member+1}'
    meta=read(stem.with_suffix('.json'))
    d=stem.with_suffix('.cir').read_text()
    check,=[r for r in read(F)['checks'] if r['setting']=='half-all' and r['model']==model]
    assert check['fixture']==fingerprint(d)==meta['fixture']==meta['fit']['transient']
    assert check['trim_ohm']==meta['fit']['trim_ohm']
    assert not any(meta[k] for k in ('release','hardware_verified','operation_authorized'))
    assert meta['request']['side']==member and meta['request']['pf']==1000
    assert 'R616 OUT_BUF OUT_AC 560.0' in d and 'VLV pos15 0 15' in d
    assert all(x in d for x in ['Cport port 0 1000p','Lmag ex fn 0.1','Lleak aftercu ex 7.799288355e-06'])
    return d,meta,sha(stem.with_suffix('.json'))


def parts(path):
    rows={}
    for chunk in path.read_text().split('(footprint ')[1:]:
        ref=re.search(r'\(property "Reference" "([^"]+)"',chunk)
        val=re.search(r'\(property "Value" "([^"]+)"',chunk)
        if ref and val:rows[ref[1]]=(val[1],re.findall(r'\(net "([^"]+)"\)',chunk))
    return rows


def board():
    assert bind.check()==read(bind.OUT)
    old,area,_=h.evidence()
    actual,shunts,pcb=bind.readback(old,area)
    m=parts(MAIN)
    assert m['R909']==('5.76k',['FX_TRIM','FX_FB'])
    assert m['R910']==('18.2k',['FX_FB','FX_TAP'])
    assert m['R911']==('20.0k',['FX_TAP','FX_LV_GAIN_OUT'])
    assert m['RV901']==('5k',['FX_TRIM','GND','GND'])
    assert m['U901'][0]=='OPA134PA' and m['R908']==('1k',['PEDAL_RETURN','FX_IN'])
    assert m['R100']==('1M',['PEDAL_RETURN','GND'])
    assert m['C22']==('270p',['PI_P1','PI_P2']) and m['C150']==('22p',['OT_4','NFB_NODE'])
    assert m['R150']==('12k',['PRES_STOP','PRES_TOP'])
    rev=parts(REVERB)
    assert rev['R616']==('560',['OUT_BUF','OUT_AC']) and rev['R618'][0]=='1M'
    return actual,shunts,pcb


def input_cards(data,values,pf,version):
    actual,shunts,_=data
    deck=h.fixture(actual,shunts,(15,15,False,100))
    def node(s):
        return {'FX_LV_GAIN_OUT':'low','0':'0','VA':'eqv','VP':'eqv'}.get(s,'k_'+s)
    cards=['Veqsense eqv pos15 0']
    for line in deck[1:]:
        if line.startswith(('.', 'Rsource ','Vva ','Vvp ')):continue
        ref,x,y,v=line.split()
        if ref in INDEX:v=f'{values[INDEX[ref]]:.13g}'
        if ref=='C6':v=f'{pf[0]-1180:.10g}p'
        if ref=='C9':v=f'{pf[1]-736:.10g}p'
        if version=='H' and ref in ('R219','R220'):v='499'
        cards.append(' '.join([ref[0]+'car_'+ref,node(x),node(y),v]))
    cards+=['Xfilter k_LP_IN k_EQ_OUT eqv 0 k_EQ_OUT TLV9152',
            'Xmid k_BIAS5 k_FB eqv 0 k_EQMID TLV9152',
            '.nodeset v(k_MID_RAW)=7.5 v(k_BIAS5)=7.5 v(k_EQMID)=7.5 v(k_ACIN)=7.5 v(k_DIV)=7.5 v(k_SUM_LP)=7.5 v(k_LP_IN)=7.5 v(k_EQ_OUT)=7.5 v(k_FB)=7.5 v(k_COMP)=7.5']
    assert sum(s.startswith('Ccar_Cpcb')for s in cards)==16
    assert 'Rcar_R17 k_MID_RAW k_BIAS5 10000' in cards
    assert len(cards)==len(set(s.split()[0]for s in cards))
    return '\n'.join(cards)


def fixture(data,case,condition,trim,version='K',bank=(1198.,783.)):
    assert version in ('K','H') and case in ('nominal',*ENDPOINTS)
    assert condition in ('fit','held') and 0<=trim<=5000
    nominal=case=='nominal'
    fitting=condition=='fit'
    member=int(case=='lighter')
    raw,meta,_=source(member)
    q=meta['request']
    fit=meta['fit']
    # Keep the full former receiving circuit, bridge filter and winding.
    start=raw.index('Veqsense ')
    end=raw.index('Bsrcp srcp ')
    assert all(x in raw[start:end]for x in ['Xfilter ','Xmid ','RcontactF ','Cpcb21 ','RinputP '])
    assert raw.count('Bpedal pedal 0 V=1.35*min(time*20000/2,1)*sin(2*pi*20000*time)')==1
    raw=raw.replace('Bpedal pedal 0 V=1.35*min(time*20000/2,1)*sin(2*pi*20000*time)',AC)
    start=raw.index('Veqsense ')
    end=raw.index('Bsrcp srcp ')
    raw=raw[:start]+'CARDS\n'+raw[end:]
    row=fit['corner']['before' if fitting else 'after']
    vals=[43200,5100,5490,10000,2.2e-6,None,None,60000,1.5e-6] if nominal else row
    pf=bank if nominal else [bank[j]+row[5+j]*1.e12-meta['pcb'][key] for j,key in enumerate(('Cf_bank_pF','Cg_bank_pF'))]
    prefix=input_cards(data,vals,pf,version)
    d=raw.replace('CARDS',prefix)
    d=d.replace('v(signal)=0','v(k_LINP)=3 v(k_LINN)=3')
    side=0 if fitting or nominal else (1-2*member)
    ratio=10**((20-.1*side)/20)/2
    for leg,value in [('p',ratio),('n',-ratio)]:
        original,=[s for s in d.splitlines()if s.startswith('Bsrc'+leg+' ')]
        assert original.endswith('*v(signal)')
        d=d.replace(original,f'Bsrc{leg} src{leg} 0 V=7.5+({value:.16g})*v(k_LINP,k_LINN)')
    if fitting or nominal:
        track=q['copper']
        bridge=.09+(0.012745625 if nominal else q['cal_choke_ohm'])+track['cold_before_ohm']
        for leg in 'pn':
            d=replace(d,'Rbridge'+leg,bridge)
            if nominal:
                d=replace(d,'Cfilter'+leg,680e-9)
                d=replace(d,'Lfilter'+leg,6.5e-6)
        d=replace(d,'Rlowcopper',.7+track['cold_pair_ohm'])
        d=replace(d,'Rhighcopper',165.5 if nominal else q['high'])
    d=replace(d,'RLOW1',RG*(1+side*.0006)+trim*(1+side*.006))
    d=replace(d,'RLOW2',RF*(1-side*.0006))
    assert 'Veqsense eqv pos15 0' in d and 'Xfilter ' in d and 'VINPUT pedal' in d
    return d


def calibrate(data,case,bank=(1198.,783.)):
    t=2091.
    for i in range(4):
        d=variant(fixture(data,case,'fit',t,bank=bank),12500,'active')
        wave,dc=sweep(d,True)
        level=float(abs(wave['fx_return'][0])*.1/np.sqrt(2))
        if abs(level-TARGET)<.00001:
            assert 110.6<t<4359.4
            return t,level
        t=RF/((1+RF/(RG+t))*TARGET/level-1)-RG
    raise ValueError((case,level,t))


if __name__=='__main__':
    data=board()
    for case in ('nominal',*ENDPOINTS):
        trim,level=calibrate(data,case)
        for condition in ('fit','held'):
            d=variant(fixture(data,case,condition,trim),12500,'active')
            wave,dc=sweep(d)
            z=wave['fx_return']/wave['tip']
            print(case,condition,trim,level,dc,abs(z[np.searchsorted(GRID,POINTS)]),flush=True)

