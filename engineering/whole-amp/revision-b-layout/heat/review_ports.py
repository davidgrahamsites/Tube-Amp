"""Replace the former two-terminal DR_P3 path with the physical equal pair. Keep one current."""
from contextlib import contextmanager
from unittest.mock import patch
from pathlib import Path
import numpy as np
import assign
import transfer
from mesh import read,sha

NET='DR_P3'


def pair(store):
    path=store/'physical-ports.npz'
    trial=read(store/'thermal-inputs.json')
    doc=store/'physical-ports.json'
    info=read(doc)
    assert info['basis_file_hash']==sha(path)==trial['products'][path.name]
    assert info['pcb_hash']==trial['pcb_hash']and sha(doc)==trial['products'][doc.name]
    assert not info['release'] and not info['hardware_verified']
    group=info['groups'][NET]
    assert group['anchor']=='J1003.1'and group['sinks']==['R21.2','R146.2']
    assert group['elements']==[[0,0],[0,1],[1,1]]
    assert group['grid_mm']==.075
    with np.load(path,allow_pickle=False)as doc:raw=doc[NET]
    amps=np.array([.5,.5])
    q=np.outer(amps,amps)
    factors=np.array([q[i,j]for i,j in group['elements']])
    values=raw[:,4:]@factors
    ohm=amps@np.array(group['terminal_ohm'])@amps
    assert values.min()>-1.e-14 and abs(values.sum()-ohm)<1.e-9
    assert np.max(abs(values-raw[:,4:].sum(axis=1)/4))<1.e-12
    return np.column_stack([raw[:,:4],np.maximum(values,0)])


@contextmanager
def bind(store,parts):
    matrix=pair(store)
    original=transfer.path_table
    singles=transfer.singles
    with patch.object(assign,'geometry',parts):
        mapped={key:assign.pins.__wrapped__(key)for key in ('main','power','reverb')}
    pins=mapped['main']
    assert pins[NET]=={'R21.2','R146.2','J1003.1'}
    assert len(pins['B_PRE'])==6 and len(pins['DR_CF'])==5
    assert all(k in pins['B_PRE'] for k in ('R21.1','R146.1'))
    count=[]
    def series(row):
        if row['net']!=NET:return original(row)
        assert not count and row['source']=='J1003.1' and row['sink']in pins[NET]
        count.append(NET)
        a=row['calculation_A']
        w=matrix[:,4]*a*a
        row.update(sink='R21.2 + R146.2',method='equal 200k pair',mohm=float(matrix[:,4].sum()*1000),
                   watts=float(w.sum()),hole_W=float(w[matrix[:,0]>0].sum()))
        return matrix
    def current(s,entries,tag,net,rec):
        if tag=='main'and net==NET:
            assert net not in entries[tag]and not rec['allocated']
            return s.lands['R21']['A'],'R21 aggregate via equal physical branches'
        return singles(s,entries,tag,net,rec)
    with (patch.object(transfer,'path_table',series),patch.object(transfer,'singles',current),
          patch.object(assign,'pins',lambda tag:mapped[tag])):
        yield
    assert count==[NET]
