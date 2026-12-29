"""Read 34 T05-F networks. Replay a closed J7 and a matched bridge input."""
import numpy as np
import model_f as m
from model_f import read,sha,E,BOARD
import loads_b as parent
from loads_b import first
from unittest.mock import patch
import support_f as support
allocate_d=parent.allocate
plane_d=parent.wires.planes
stored_labels=parent.wires.plane.LABELS
currents_d=parent.control.currents


class Reader(first.lm.Reader):
    def __init__(self,work,thin):
        self.mode='thin' if thin else 'nominal'
        self.items={}
        self.files={}
        self.files['native-F']=sha(m.PROOF/'seal.json')
        for label in ['signal-'+self.mode,'junctions','rail-GND-'+self.mode+'-80','rail-BENCH_15V-'+self.mode+'-80']:
            p=E/(label+'.json')
            doc=read(p)
            assert doc['board']==sha(BOARD) and not doc['release'] and not doc['hardware_verified']
            cells=(work/'carrier-b'/'carrier-current'if label.startswith('rail-')else E)/(label+'.npz')
            assert sha(cells)==doc.get('cells_sha256',doc.get('cells_hash'))
            self.files[p.name]=sha(p)
            with np.load(cells,allow_pickle=False)as f:
                if label=='junctions':
                    source,=[v for v in doc['rows']if v['mode']==self.mode and v['pitch_mm']==.035]
                    for pole in 'PN':
                        self.add('LO_'+pole,source['legs'][pole]['junction'],f[self.mode+'_'+pole+'_junction'])
                else:
                    for k,group in doc['groups'].items():self.add(k,group,f[k])
        assert len(self.items)==34 and self.items['BIAS5'].terminals==['U1.5']
        assert set(self.items['MID_RAW'].terminals)=={'R1.2','R2.1','R17.1'}
        for key,items in m.LABELS.items():assert self.items[key].terminals==items[1:]
        for key,term in zip(('AC_P','AC_N','LINP','LINN','R1_TOP'),('R18.1','R19.1','U2.10','U2.11','R1.1')):
            assert self.items[key].terminals==[term]


def currents(reader,op,ctrl,row):
    data=op['transfer']
    v=currents_d(reader,op,ctrl,support.equivalent(row,data['resistance_ohm']))
    k=reader.items['MID_RAW'].terminals.index('R17.1')
    assert not v['MID_RAW'][k].any() and 'BIAS5' not in v
    zeros=np.zeros((1,1))
    pair=v.get('LINP',zeros)
    assert abs(pair[0,0]*data['resistance_ohm']-data['R18_W'])<1.e-12
    return {**v,'BIAS5':zeros,'AC_N':zeros,'LINN':zeros,'AC_P':pair,'LINP':pair,
                'R1_TOP':np.array([[op['R1_A']**2]])}


def planes(*args,**kw):
    # The legacy coefficient at the R1 feed now terminates on J7.1. Its index stays fixed.
    assert m.planes.LABELS==m.LABELS and stored_labels['GND']==m.LABELS['GND']
    old=stored_labels['BENCH_15V']
    assert [k if k!='R1.1' else 'J7.1'for k in old]==m.LABELS['BENCH_15V']
    with patch.object(parent.wires.plane,'LABELS',stored_labels):
        return plane_d(*args,**kw)


def allocate(reader,code,khz,trace,feed,stress,kind):
    signal=trace[1] if trace else None
    predicted,_=support.adjusted(signal,stress,kind)
    with patch.object(parent.control,'adjusted',support.adjusted),patch.object(parent.wires,'planes',planes):
        rec=allocate_d(reader,code,khz,trace,feed,stress,kind)
    detail=rec.detail
    heat=detail['parts_W']
    match=predicted['transfer']
    assert len(heat)==61 and set(heat).isdisjoint(('R17','R18','R19','J7'))
    heat.update(R17=0.,J7=0.,R18=match['R18_W'],R19=match['R19_W'])
    heat['U1']-=heat['R18']
    assert len(heat)==65 and min(heat.values())>=0.
    copper=detail['copper_by_net_W']
    assert copper['BIAS5']==copper['AC_N']==copper['LINN']==0. and copper['R1_TOP']>0.
    assert bool(copper['AC_P']>0.)==bool(copper['LINP']>0.)==bool(heat['R18']>0.)==bool(signal)
    assert abs(sum(heat.values())+detail['copper_W']-detail['total_board_W'])<1.e-10
    detail.update(transfer=match,R17_normal_bias_included=False,power_loss_fault_included=False)
    return rec
