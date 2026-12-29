"""Project signed moment matrices onto the real LoopViz heat tiles. All positions are board-local."""
from pathlib import Path
from dataclasses import dataclass
import sys
import numpy as np
from cables import E,read,sha,BOARD
from excitation import NAMES,MODES


@dataclass
class PathMap:
    tag:str
    terminals:list
    r:np.ndarray
    pairs:list
    cells:np.ndarray

    def watts(self,mom):
        assert mom.shape==self.r.shape
        values=np.array([mom[i,j]for i,j in self.pairs])
        z=self.cells[:,4:]@values
        reference=np.sum(mom*self.r)
        assert min(z)>-1.e-13 and abs(z.sum()-reference)<max(1.e-11,abs(reference)*1.e-5),(self.tag,reference,z.sum(),min(z))
        return np.maximum(0,z)


class Reader:
    def __init__(self,cache,thin):
        self.mode='thin'if thin else 'nominal'
        self.items={}
        self.files={}
        for label in ['signal-'+self.mode,'junctions']+['rail-'+k+'-'+self.mode+'-80'for k in ('GND','BENCH_15V')]:
            p=E/(label+'.json')
            doc=read(p)
            assert doc['board']==sha(BOARD) and not doc['release'] and not doc['hardware_verified']
            table=(cache/'carrier-current' if label.startswith('rail-')else E)/(label+'.npz')
            assert sha(table)==doc.get('cells_sha256',doc.get('cells_hash'))
            self.files[p.name]=sha(p)
            with np.load(table,allow_pickle=False)as data:
                if label=='junctions':
                    item,=[r for r in doc['rows']if r['mode']==self.mode and r['pitch_mm']==.035]
                    for pole in 'PN':self.add('LO_'+pole,item['legs'][pole]['junction'],data[self.mode+'_'+pole+'_junction'])
                else:
                    for k,q in doc['groups'].items():self.add(k,q,data[k])
        assert len(self.items)==30

    def add(self,k,q,z):
        # Convert sheet index pairs to center coordinates. Holes already use absolute mm.
        assert k not in self.items and len(z)==q['rows']
        z[z[:,0]==0,2:4]=(z[z[:,0]==0,2:4]+.5)*.5
        z[:,2:4]-=np.array([90,65])
        assert z[:,2:4].min()>0 and np.all(z[:,2:4]<[108,64])
        r=np.asarray(q['terminal_ohm'])
        assert np.min(np.linalg.eigvalsh(r))>0
        self.items[k]=PathMap(k,q['sinks'],r,q['elements'],z)

    def apply(self,mats):
        unknown=set(self.items)-set(mats)
        if set(mats)-set(self.items):raise KeyError(set(mats)-set(self.items))
        lines={}
        tiles=[]
        for k,m in mats.items():
            item=self.items[k]
            p=item.watts(m)
            take=p>1.e-18
            lines[k]=float(p.sum())
            if np.any(take):tiles.append(np.column_stack((item.cells[take,:4],p[take])))
        z=np.vstack(tiles)
        assert abs(z[:,4].sum()-sum(lines.values()))<1.e-11
        return z,lines,sorted(unknown)


def branch(m,mode,static,opamp,avcc):
    # The return supply current is positive toward ground on J2.2. Charge current at each shunt
    # enters the ground plane, so the same coefficient is negative there. Sinks are positive.
    p,n,low,c17,c18,bus,dc=np.eye(len(NAMES))
    assert mode in MODES and min(opamp,avcc,static)>=0
    zero=p*0
    ext=bus if mode=='J2' else m[5,-1]*dc
    i=ext+(static+opamp+avcc)*dc
    near=bus-ext if mode=='C20'else zero
    bulk=bus-ext if mode=='C21'else zero
    top={'LO_P':[-p,low],'LO_N':[-n,-low],'OUTPL':[p,zero],'OUTNL':[n,zero],
         'GND':[-c17,-c18,i,near,bulk,-opamp*dc],
         'BENCH_15V':[-i,-near,-bulk,opamp*dc,avcc*dc,zero]}
    return {k:np.array(v)@m@np.array(v).T for k,v in top.items()}


def steady(ra,loads,circuit):
    # The resonant filter currents use the installed parallel totals. Split them between pads
    # in nominal C4:C5:C6 and C7:C8:C9 proportion. Ignore measurement probes and op amp input bias.
    v=loads['control_V']
    stress=loads['stress']
    r=1-.01*int(stress)
    i12=v['SDZ']/(33000*r)
    i10=(loads['J4_A']-i12-(15-v['MODSEL'])/(100000*r))
    i11=loads['J4_A']-i10
    z={}
    def dc(k,**a):
        values=np.array([a.get(n,0.)for n in ra.items[k].terminals])
        assert all(n in ra.items[k].terminals for n in a)
        z[k]=np.outer(values,values)
    dc('SDZ',**{'R12.1':i12,'U2.2':i11-i12})
    dc('SD_CMD',**{'R10.1':i10,'R11.1':i11})
    dc('MODE_BD',**{'U2.1':(15-v['MODSEL'])/(1.e5*r)})
    dc('MUTE_CMD',**{'R13.2':-loads['J5_A']})
    dc('MID_RAW',**{'R1.2':-loads['R1_A'],'R2.1':loads['mid_V']/(22000*r)})
    if circuit:
        t=circuit['fit']
        a,b,c,d,cin,cf,cg,rin,c10=t['corner']['after']
        w=2j*np.pi*circuit['request']['hz']
        u=loads['U1_Vpk']
        i6=w*cg*u
        s=u+d*i6
        icf=w*cf*(s-u)
        i5=i6+icf
        i4=(s+c*i5)/b
        i3=i5+i4
        il=u/(rin+1/(w*c10))
        f=np.array([1000.,180.,20.])/1200
        g=np.array([680.,56.,circuit['request']['Cg_pF']-736])/circuit['request']['Cg_pF']
        def ac(k,sinks):
            assert all(n in ra.items[k].terminals for n in sinks)
            y=np.array([sinks.get(n,0j) for n in ra.items[k].terminals])
            z[k]=np.real(np.outer(y,y.conj()))*.5
        ac('FX_LV_GAIN_OUT',{'J1.1':-i3})
        ac('ACIN',{'R3.1':i3})
        ac('DIV',{'R4.1':i4,'R5.1':i5})
        ac('SUM_LP',{'C5.1':icf*f[1],'C6.1':icf*f[2],'R5.2':-i5,'R6.1':i6})
        ac('LP_IN',{'C8.1':i6*g[1],'C9.1':i6*g[2],'R6.2':-i6})
        ac('EQMID',{'C8.2':-i6*g[1],'C9.2':-i6*g[2],'R4.2':-i4,'U1.7':i6+i4})
        ac('EQ_OUT',{'C4.2':-icf*f[0],'C5.2':-icf*f[1],'C6.2':-icf*f[2],'U1.1':icf-il})
        ac('LINP',{'U2.10':il})
        assert abs(abs(i3)**2*a*.5-loads['support_W']['R3'])<1.e-12
    return z
