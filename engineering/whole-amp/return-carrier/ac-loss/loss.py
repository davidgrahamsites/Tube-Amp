"""Test R+jX pairs against the frozen T05-G circuit. FB-460."""
from pathlib import Path
from math import pi,sqrt
from itertools import product
import sys,json,hashlib
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
REV=BASE.parent/'revision-b'
sys.path.insert(0,str(REV/'return-ripple'))
import network as net
OUT=HERE/'evidence/loss.json'
MODELS=dict(PSpice=dict(url='https://www.we-online.com/components/products/download/PSpice_WE-HCI%20(rev26a).zip',
    archive='cc30be33b8013566ec8d4650a4ccfbae81cc752d5c3a481908b11a25057bbc28',
    sha256='0113c62b7e93c14a926b63f18d6f105a119909ab260fc6814d2e056693ee7359',part='HCI_1050_744325650_6u5',series_R='inside'),
    Spectre=dict(url='https://www.we-online.com/components/products/download/Spectre_WE-HCI%20(rev26a).mod',
    sha256='10797a2dabce85acfe65d4472b943e1427b00f23391cfc53f7c2c06dd548cc26',part='ind_WE_HCI_1050_744325650_6.5u',series_R='outside'))
ORDERS=(1,3,5,7,9)
FREQ=(376000,400000,424000)
# Both AC models are small signal. The last two rows inject mismatch by assumption.
PAIRS=dict(equal=[6.5,6.5,680,680,1,1,1,1],
           same=[6.487,6.513,679.32,680.68,1,1,1,1],
           crossed=[6.487,6.513,680.68,679.32,1,1,1,1],
           X2=[6.37,6.63,693.6,666.4,1,1,1,1],
           spread1=[6.487,6.513,680.68,679.32,.9,1.1,1.1,.9],
           spread2=[6.487,6.513,680.68,679.32,1.1,.9,.9,1.1])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def inductor(s,L,r,rp,model):
    if model=='DC':return r+s*L
    inside=(model=='PSpice')
    return (0 if inside else r)+1/(1/(s*L+(r if inside else 0))+1/rp+s*5.83e-12)
def run(w,pts,rc,rs,f,rail,esr,pair,mode):
    lp,ln,cp,cn,dp,dn,ap,an=PAIRS[pair]
    legs=[net.Leg(L*1e-6,C*1e-9,rc*d,rs) for L,C,d in ((lp,cp,dp),(ln,cn,dn))]
    total=[0.,0.]
    copper=[0.,0.]
    caps=vd2=0.
    error=0.
    for k in ORDERS:
        hz=k*f
        s=2j*pi*hz
        entry=pts[hz]
        yl=complex(*entry['admittance_S'])+s*w.pF*1e-12
        core=1/(1/(s*net.LMAG)+net.TURNS**2/(w.high+1/yl))
        y=1/(w.low+s*w.leakage+core)
        z=[inductor(s,b.L,b.choke,a*1693,mode) for b,a in zip(legs,(ap,an))]
        g,h=[1/(rs+x) for x in z]
        u,v=[1/(esr+1/(s*x.C)) for x in legs]
        a,b=g+u+y,h+v+y
        e=net.source(hz,k)*rail/net.RAIL/sqrt(2)
        p,n=e*(g*b+h*y)/(a*b-y*y),e*(h*a+g*y)/(a*b-y*y)
        i,j=(e-p)*g,(e-n)*h
        t=(p-n)*y
        assert max(abs(i-p*u-t),abs(j-n*v+t))<1.e-10
        cap=esr*(abs(p*u)**2+abs(n*v)**2)
        watt=cap+(rs+z[0].real)*abs(i)**2+(rs+z[1].real)*abs(j)**2+abs(p-n)**2*y.real
        error=max(error,abs(watt-e*(i+j).real))
        vd2+=abs(p-n)**2
        caps+=cap
        for idx,amps in enumerate((i,j)):
            total[idx]+=1000*abs(amps)**2*z[idx].real
            copper[idx]+=1000*abs(amps)**2*legs[idx].choke
    assert error<1.e-10
    if mode=='DC' and esr==0:
        ref=net.spectrum(f,ORDERS,*legs,w,pts)
        assert abs(ref['choke_mW']*(rail/net.RAIL)**2-sum(total))<1.e-9
        assert abs(ref['winding_Vrms']*(rail/net.RAIL)-sqrt(vd2))<1.e-11
    return dict(choke_mW=total,excess_over_I2R_mW=[a-b for a,b in zip(total,copper)],
        capacitor_pair_mW=caps*1000,winding_mVrms=sqrt(vd2)*1000,balance_W=error)
def solve():
    pcb=BASE/'revision-g/board/T05_Return.kicad_pcb'
    files=[BASE/'revision-g/evidence/seal.json',BASE/'heat-inputs/conditions.json',REV/'evidence/choke-fitted.json',REV/'return-ripple/evidence/load.json']
    seal,heat,fit,load=[json.loads(p.read_bytes()) for p in files]
    assert sha(pcb)==seal['files'][pcb.name]
    parts=pcb.read_text().split('(footprint "')
    for ref,mpn in (('L1','744325650'),('L2','744325650'),('C17','1812B684K251NT'),('C18','1812B684K251NT')):
        fp,=[p for p in parts if f'(property "Reference" "{ref}"' in p]
        assert f'(property "Trial part" "{mpn}"' in fp
    row,=[r for r in fit['cases'] if r['case']==heat['stress_case']]
    q=row['request']
    assert q['part']=='744325650' and q['pf']==1000
    v=row['fit']['winding']
    w=net.Winding(v['Rlowcopper'],v['Rhighcopper'],v['Lleak'],q['pf'])
    pts={p['hz']:p for p in load['samples']}
    rows=[]
    for f,rail,esr,pair in product(FREQ,(14.25,15,15.75),[0]+heat['output_caps']['sensitivity_ESR_ohm'],PAIRS):
        results={m:run(w,pts,q['choke_ohm'],q['switch_ohm'],f,rail,esr,pair,m) for m in ('DC',*MODELS)}
        if pair=='equal':assert max(r['winding_mVrms'] for r in results.values())<1.e-9
        rows.append(dict(f_Hz=f,rail_V=rail,esr_ohm=esr,pair=pair,models=results))
    assert len(rows)==216
    maximum=max((max(o['excess_over_I2R_mW']),i,m) for i,r in enumerate(rows) for m,o in r['models'].items())
    budget=max(heat['unknown_loss']['choke_excess_W_each'])*1000
    return dict(source_sha256={str(p.relative_to(BASE.parent)):sha(p) for p in files+[pcb,Path(__file__),Path(net.__file__)]},
        model=MODELS,constants=dict(Rp_ohm=1693,Cp_pF=5.83,Rs_20C_ohm=.0125,hot_Rs_design_ohm=q['choke_ohm'],
            switch_ohm=q['switch_ohm'],orders=ORDERS,edge_s=net.EDGE,wire=w._asdict(),magnetizing_H=net.LMAG,turns=net.TURNS),
        pair_fields='L1 L2 uH, C17 C18 nF, DCR factors P N, Rp factors P N',pairs=PAIRS,
        scope='Half-duty idle. Rail and mismatch stresses are assumed. Small signal only. No core temperature or saturation prediction.',
        budget_excess_each_mW=budget,peak_excess_mW=maximum[0],peak_row_index=maximum[1],peak_model=maximum[2],
        excess_headroom_mW=budget-maximum[0],hardware_verified=False,release=False,rows=rows)
if __name__=='__main__':
    assert __debug__
    data=solve()
    s=json.dumps(data,indent=1,allow_nan=False)+'\n'
    if '--check' in sys.argv:assert OUT.read_text()==s
    else:OUT.write_text(s)
    print(data['peak_excess_mW'],data['excess_headroom_mW'],data['rows'][data['peak_row_index']])
    for r in data['rows']:
        if r['rail_V']==15 and r['f_Hz']==400000 and r['esr_ohm']==.01:print(r['pair'],[(k,round(sum(v['choke_mW']),4),round(v['winding_mVrms'],5)) for k,v in r['models'].items()])
