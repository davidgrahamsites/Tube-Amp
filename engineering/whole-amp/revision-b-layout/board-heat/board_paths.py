"""Feed the existing three-board solver signed port losses from exactly the assembled artwork."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys,json
import numpy as np
from scipy import sparse
from binding import L,E,SOURCE,HERE,REF,CAN,PARENT,OUT,NATIVE,HOLD,read,sha,check,manifest
sys.path.insert(0,str(CAN))
import discharge_inputs as fit
from discharge_inputs import stack,heat
import grid_board as grid
transfer=stack.transfer
OLD=('B_PRE','B_EARLY','HREF')
SERIES=tuple('/04    Screen and preamp filters/EARLY_'+k for k in 'AB')
EXTRA=('R550','R551','R552')
COPPER=E/'ports.json'
TABLE=E/'ports.npz'
PLANE=E/'ground.json'
CURRENT_FRACTION=1./300
GROUND=fit.E/'pose-return.json'


def records():
    signed=read(SOURCE/'project.json')
    assert signed['board_hash']==check()and signed['identity']==sha(SOURCE/'identity.json')
    assert signed['candidate'][str(NATIVE.relative_to(OUT))]==sha(NATIVE)
    ports=read(COPPER)
    plane=read(PLANE)
    old=read(CAN/'evidence/wide-branches.json')
    for doc in [ports,plane]:
        assert doc['pcb_hash']==check()and doc['prior']==sha(PARENT)
        assert doc['revision']==old['revision']==grid.mesh.version()
        assert all(sha(L/k)==v for k,v in doc['inputs'].items())
        assert all(doc[k]==v for k,v in HOLD.items())
    assert ports['table']==sha(TABLE) and set(ports['ports'])==set(ports['foil'])=={*OLD,*SERIES}
    prior=old['copper']
    new=ports['copper']
    assert {k for k in prior if prior[k]!=new.get(k)}=={*OLD,'GND'}
    assert set(new)-set(prior)==set(SERIES)and len(new)==117
    a=read(GROUND)['group']
    b=plane['group']
    assert all(a[k]==b[k]for k in ('source','sink','net','calculation_A','grid_mm','full_plane'))
    assert not b['warnings'] and b['residual']<1.e-6 and b['grid_mm']==.075 and b['full_plane']
    return ports,plane


def join(folder,ports,plane):
    # Fit the three changed matrices into the parent stack. Attach the two new series paths separately.
    fit.combine(folder)
    def rekey(kind,key='pcb_hash'):
        row=read(folder/f'power-{kind}.json')
        assert row[key]==sha(PARENT) and row['revision']==ports['revision']
        row.update(unchanged_rows_from=row[key])
        row[key]=ports['pcb_hash']
        return row
    foil=rekey('foil')
    transfer_doc=rekey('ports')
    enable=rekey('enable','geometry_hash')
    for net in OLD:
        foil['groups'][net]=ports['foil'][net]
        row=ports['ports'][net]
        source=transfer_doc['groups'][net]
        extra={'B_PRE':['R550.1'],'B_EARLY':['R552.2'],'HREF':[]}[net]
        assert source['anchor']==row['anchor'] and source['sinks']+extra==row['sinks']
        transfer_doc['groups'][net]=row
    foil['groups']['GND']={k:v for k,v in plane['group'].items()if k not in ('tile_W','hole_W_by_layer')}
    foil['groups']['GND']['tiles_from']='power-plane.json'
    file=folder/'power-ports.npz'
    assert sha(file)==transfer_doc['basis_file_hash']
    with np.load(file,allow_pickle=False)as old,np.load(TABLE,allow_pickle=False)as revised:
        assert set(old.files)==set(transfer_doc['groups'])and set(revised.files)==set(ports['ports'])
        matrix={k:revised[k]if k in OLD else old[k]for k in old.files}
    np.savez_compressed(file,**matrix)
    transfer_doc['basis_file_hash']=sha(file)
    for k,doc in [('foil',foil),('ports',transfer_doc),('plane',plane),('enable',enable)]:
        (folder/f'power-{k}.json').write_text(json.dumps(doc,allow_nan=False,separators=(',',':')))
    return {p.name:sha(p)for p in folder.iterdir()}


def add_series(problem,ports):
    # Keep signed matrices and the original two nodes of each string trace.
    network=problem.t
    assert len(network.groups)==264
    model=problem.m.net.boards['power']
    columns=[network.matrix]
    with np.load(TABLE,allow_pickle=False)as source:
        for net in SERIES:
            part=ports['ports'][net]
            k,data,via=transfer.distribution(model,source[net])
            assert data.shape==(len(k),1)and part['elements']==[[0,0]]
            at=sum(c.shape[1]for c in columns)
            col=sparse.csc_matrix((data[:,0],(k,np.zeros(len(k),dtype=int))),shape=(network.matrix.shape[0],1))
            assert abs(col.sum()-part['terminal_ohm'][0][0])<1.e-9
            columns.append(col)
            path=transfer.clean(ports['foil'][net])
            network.groups.append(transfer.Offset('power',net,path,part,at,at+1,via))
    network.matrix=sparse.hstack(columns,format='csc')
    network.watt=np.ravel(network.matrix.sum(axis=0))
    assert len(network.groups)==266 and network.groups[-1].end==len(network.watt)


def split(original):
    def branch(case,fault=None):
        assert fault is None
        rows=original(case)
        power=rows['power']
        current=power['B_PRE'][1]
        branch=current*CURRENT_FRACTION
        assert abs(current-case.lands['R17']['A'])<1.e-12
        power['B_PRE'][1]=current-branch
        power['B_PRE'].append(branch)
        power['B_EARLY'].append(-branch)
        for net in SERIES:power[net]=[branch]
        return rows
    return branch


class Stage:
    def __init__(self,folder):self.folder=folder
    def __truediv__(self,name):
        if name==NATIVE.name:return NATIVE
        if name in ('power-geometry.json','power-audit.json'):return E/name
        assert name.startswith('tray-copper-power-') and name.endswith('.npz')
        return self.folder/name


@contextmanager
def circuit(folder,h,mode):
    main=stack.control(fit.KEY)
    ports,plane=records()
    path=folder/'assembled'
    record=grid.verify(path)
    geo=read(E/'power-geometry.json')
    native=geo['parts']
    original=read(CAN/'evidence/power-geometry.json')['parts']
    assert set(native)-set(original)==set(EXTRA)and len(original)==212
    # One electrical budget entry for the parallel bank. Its four bodies are expanded in feed_bodies.py.
    base={**geo,'parts':{k:native[k]for k in original}}
    with TemporaryDirectory(dir=folder,prefix='current-assembly-')as root:
        store=Path(root)
        signature=join(store,ports,plane)
        def confirm(key):
            assert key==fit.KEY and sha(stack.WIDE)==main['pcb_hash']
            assert sha(NATIVE)==geo['pcb_hash']==record['stats']['pcb_hash']
            assert all(sha(store/k)==v for k,v in signature.items())
            return main
        def power(where):
            assert where==folder
            return Stage(path),NATIVE,base,record
        with (patch.object(stack,'POWER',NATIVE),patch.object(stack,'control',confirm),
              patch.object(stack.relief,'control',power),patch.object(stack.relief.build,'STORE',store),
              patch.object(transfer,'split',split(transfer.split)),
              stack.circuit(folder,float(h),mode,fit.KEY)as pair):
            add_series(pair[0],ports)
            yield pair
    assert not store.exists() and main==stack.control(fit.KEY)
    check()


if __name__=='__main__':
    assert __debug__
    with circuit(Path(sys.argv[1])/'board',2.,'target')as (p,rows):
        print('board_paths.py',p.n,len(p.t.groups),p.t.plan,list(rows))
