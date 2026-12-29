"""Apply small-signal changes at five AC ports and check against direct SPICE solutions."""
from pathlib import Path
import sys
import numpy as np
import postamp as p

ac=p.ac
PORTS=(('speaker','0'),('pres_top','0'),('pi_p1','pi_p2'),('rx_fb','nfb_node'),('ot_4','0'))
START=3
READ=('speaker','pres_top','pi_p1','pi_p2','rx_fb','nfb_node','ot_4','ot_pa','ot_pb','fx_return')


def basis(deck,ppd=120,equiv=None):
    # Column 0 excites the input. Columns 1 and 2 probe the feedback loop.
    # Each additional column injects 1 A at one AC port. Rows 0 to 4 read those ports.
    zero=ac.change(deck,'R31 OT_4 NFB_NODE 100000.0','R31 rx_fb NFB_NODE 100000.0')
    assert 'CFB' not in zero and 'RV9A PRES_TOP 0 12500.0' in zero
    nodes=READ if equiv is None else READ[:-1]+('mix_out',)
    dry='Vdry test_in 0' if equiv is None else 'Idry 0 MIX_OUT'
    columns=[]
    worst=0.
    for i in range(START+len(PORTS)):
        test=ac.change(zero,dry+' DC 0 AC 1',dry+f' DC 0 AC {int(i==0)}')
        aux=[f'Vprobe rx_fb ot_4 DC 0 AC {int(i==1)}',f'Iprobe 0 rx_fb DC 0 AC {int(i==2)}']
        if i>=START:
            pos,neg=PORTS[i-START]
            aux.append(f'Iport {neg} {pos} DC 0 AC 1')
        f,z,op=ac.run_ac(ac.append_elements(test,aux),nodes,('vprobe',),f'dec {ppd} .1 10000000')
        ac.SP.cmd('remcirc')
        if not columns:
            dc=op
            freq=f
        assert np.array_equal(freq,f)
        worst=max(worst,max(abs(dc[n]-op[n]) for n in dc))
        z['0']=0.
        column=np.array([*(z[a]-z[b] for a,b in PORTS),z['rx_fb'],z['vprobe'],z[nodes[-1]]])
        columns.append(column)
    assert worst<1.e-5
    table=np.stack(columns,axis=1)
    assert np.isfinite(table).all() and len(freq)==8*ppd+1 and table.shape==(8,8,len(freq))
    if equiv is not None:
        freq2,y,i,v,u,_=equiv
        assert np.array_equal(freq2,freq)
        q=-y/(1+y*table[7,0])
        table+=(table[:,0:1]*q)*table[7:8]
        table[:,0]*=i
        table[7]*=u
        table[7,0]+=v
        assert np.isfinite(table).all()
    return freq,table,dc,worst


def change(z,idx,delta):
    # i = -delta * (v + Zii*i), solved independently at each frequency.
    col=START+idx
    gain=-delta/(1.+delta*z[idx,col])
    assert np.isfinite(gain).all()
    return z+(z[:,col:col+1]*gain)*z[idx:idx+1]


def load_change(j,tap,load):
    if load=='rated':return 0.
    cable=j*2e-9
    if load=='rated_cable':return cable
    if load=='rising_cable':
        impedance=tap+3*tap/(1.+2*np.pi*2000/j)
    else:
        q=p.SPEAKERS[int(load.split('_')[1])]
        s=p.spk
        coil=sum(1/(1/b['R_ohm']+1/(j*b['L_H'])) for b in q['branches'])
        movement=1/(1/s.RM+1/(j*s.LM)+j*s.CM)
        impedance=s.RE+coil+movement
    return cable+1/impedance-1/tap


def load_ports(z,j,tap,pres,load):
    h=z if load=='rated' else change(z,0,load_change(j,tap,load))
    return h if pres==.5 else change(h,1,1/max(1.,25000*(1-pres))-1/12500.)


def components(h,j,pi,fb,damp=None):
    if pi!=47:h=change(h,2,j*(pi-47)*1e-12)
    if fb:h=change(h,3,j*fb*1e-12)
    if damp:
        r,c=damp
        h=change(h,4,1/(r+1/(j*c*1.e-9)))
    return h


def read(h):
    v,i=({name:h[k,c] for name,k in (('rx_fb',5),('vprobe',6))} for c in (1,2))
    return ac.return_ratio(v,i,'rx_fb'),h[0,0],h[7,0]

def compare(deck,tap,f,z,pres,load,pi,fb,damp=None,check=False):
    j=2j*np.pi*f
    h=components(load_ports(z,j,tap,pres,load),j,pi,fb,damp)
    ratio,out,_=read(h)
    r=ac.analyze(f,ratio,out)
    d=p.direct(deck,tap,pres,load,pi,fb,damp)
    test=ac.measure(d,crosscheck=check)
    deviations=[]
    for field in ('min_gain_margin_dB','min_unity_angle_deg','HF_peak_relative_1k_dB'):
        target=test[field if field!='HF_peak_relative_1k_dB' else 'peak_dB_1k_to_100k']
        if target is None:
            assert r[field] is None
        else:deviations.append(abs(target-r[field]))
    for hz,row in r['points'].items():
        deviations.append(abs(test['response_dB_vs_1k'][hz]-row['relative_1k_dB']))
    assert max(deviations)<.01,(pres,load,pi,fb,tap,max(deviations),deviations)
    return dict(max_dB_or_deg=max(deviations),test=test,presence=pres,load=load,pi_pF=pi,feedback_pF=fb,damping=damp)


if __name__=='__main__':
    folder=Path(sys.argv[1])
    s,c=p.source(folder,p.sample(folder),sys.argv[2] if len(sys.argv)>2 else 'bridge')
    w,d,err=p.options(s,c)[3]
    from norton import split,equivalent
    amp,branch=split(d)
    f,z,dc,worst=basis(amp,equiv=equivalent(folder,branch))
    print('basis',w['tap'],err,worst,dc,flush=True)
    for l in p.loads(8):
        for a in (0.,.5,1.):
            q=compare(d,8,f,z,a,l,100,12,(5.6,470),check=a==.5 and l=='rated')
            print('check',l,a,q['max_dB_or_deg'],q['test']['peak_dB_1k_to_100k'],flush=True)
