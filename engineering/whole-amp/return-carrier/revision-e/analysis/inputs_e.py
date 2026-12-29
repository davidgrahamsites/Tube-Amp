"""Read 31 T05-E networks. Compare equal load with D, excluding the input bias and power loss fault."""
import numpy as np
import model_e as m
from model_e import read,sha,E,BOARD
import loads_b as parent
from loads_b import first
allocate_d=parent.allocate
currents_d=parent.control.currents


class Reader(first.lm.Reader):
    def __init__(self,work,thin):
        self.mode='thin' if thin else 'nominal'
        self.items={}
        self.files={}
        self.files['native-E']=sha(m.PROOF/'seal.json')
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
        assert len(self.items)==31 and self.items['BIAS5'].terminals==['U1.5']
        assert set(self.items['MID_RAW'].terminals)=={'R1.2','R2.1','R17.1'}
        for key,items in m.planes.LABELS.items():assert self.items[key].terminals==items[1:]


def currents(reader,op,ctrl,row):
    v=currents_d(reader,op,ctrl,row)
    # One explicit zero for input bias. Maintain the historical no-bias comparison.
    k=reader.items['MID_RAW'].terminals.index('R17.1')
    assert not v['MID_RAW'][k].any() and 'BIAS5' not in v
    return {**v,'BIAS5':np.zeros((1,1))}


def allocate(*args,**kwargs):
    rec=allocate_d(*args,**kwargs)
    heat=rec.detail['parts_W']
    assert 'R17'not in heat and len(heat)==61 and rec.detail['copper_by_net_W']['BIAS5']==0.
    heat['R17']=0.
    rec.detail['R17_normal_bias_included']=False
    rec.detail['power_loss_fault_included']=False
    assert abs(sum(heat.values())+rec.detail['copper_W']-rec.detail['total_board_W'])<1.e-10
    return rec
