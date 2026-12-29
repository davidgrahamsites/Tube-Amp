"""Export the KiCad drawings and both independent probe and operating maps. No heat interpolation."""
from display_set import *
from installed_paths import transfer
from unittest.mock import patch
from map_tiles import encode
from map_geometry import layout
import numpy as np


def collect(model,path,rows,observed):
    original=transfer.distribution
    merge=model.merge
    def terms(board,a):
        observed.append(a)
        return original(board,a)
    def files(where):
        extra,expected=merge(where)
        for board in NAMES:
            p=read(where/(board+'-foil.json'))['groups']
            if board!='reverb':p['GND']=read(where/(board+'-plane.json'))['group']
            if board=='power':p.update({k:extra['foil'][k]for k in ref.SERIES})
            for k,v in p.items():rows[board,k]=v
        return extra,expected
    with patch.object(transfer,'distribution',terms),patch.object(model,'merge',files),model.circuit(path,2.,'target')as (p,info):
        coeff=np.stack([p.t.apply(engine.ref.heat.inputs(path,t)[0])[0]for t in TAGS],axis=1)
        assert len(rows)==len(observed)==len(p.t.groups)==266
        groups=p.t.groups
    return coeff,groups


def make(path,name):
    model,files,geo=select(name)
    file=E/(name+'-loads.json')
    doc=read(file)
    assert not any(doc[k]for k in HOLD)
    assert doc['boards']==model.identities() and doc['source']==model.stamp()
    assert doc['reader']==sha(HERE/'load_export.py')and doc['adapter']==sha(HERE/'display_set.py')
    assert doc['order']==list(TAGS)
    records=doc['records']
    boards={k:layout(k,files[k],geo[k],records[k])for k in NAMES}
    assert sum(len(v['parts'])for v in boards.values())==449
    rows,observed={},[]
    coeff,groups=collect(model,path,rows,observed)
    summary={}
    for group,table in zip(groups,observed,strict=True):
        b,k=group.tag,group.key
        rec=records[b][k]
        assert group.path==rec['probe']
        v=rows[b,k]
        assert v['net']==group.path['net']
        probe=group.path
        layer_count=len(boards[b]['layers'])
        if (b,k)==('main','DR_P3'):
            test=table
        else:
            assert transfer.clean(v)==probe,(b,k)
            test=transfer.path_table(v)
        try:
            sample,values=encode(test,np.array([[probe['calculation_A']**2]]),[probe['watts']],layer_count)
            rec.update(sample=sample,layers_W=values[0].tolist())
            w=coeff[group.start:group.end]
            goals=np.array([rec['cases'][tag]['W80'] or 0. for tag in TAGS])
            if group.part:
                rec['port'],profile=encode(table,w,goals,layer_count)
                rec['elements']=group.part['elements']
            else:
                assert np.array_equal(table,test)
                profile=w.T@values/(probe['calculation_A']**2)
                assert np.all(abs(profile.sum(axis=1)-goals)<2.e-6*goals+1.e-12)
            for ix,t in enumerate(TAGS):
                d=rec['cases'][t]
                if d['A']is None:
                    assert not w[:,ix].any()
                    continue
                d.update(coeff=w[:,ix].tolist(),layers_W=profile[ix].tolist())
        except Exception:
            print('map_export.py failed',b,k,flush=True)
            raise
        s=summary.setdefault(b,dict(probes=0,tiles=0,ports=0,max_error_W=0.))
        s['probes']+=1
        s['tiles']+=sample['n']
        if group.part:s['ports']+=1
        s['max_error_W']=max(s['max_error_W'],sample['error_W'],rec.get('port',{}).get('error_W',0))
    print('map_export.py',name,summary,flush=True)
    return dict(model=name,layout=boards,nets=records,order=doc['order'],totals=doc['totals'],
        loads=sha(file),code={p:sha(HERE/p)for p in ('map_tiles.py','map_geometry.py','map_export.py')},
        summary=summary,tile_mm=.5,reference_C=80.,**HOLD)


if __name__=='__main__':
    assert __debug__
    name=sys.argv[2]
    obj=make(Path(sys.argv[1])/'board',name)
    out=E/(name+'-copper.js')
    save(out,obj,'--check'in sys.argv,name+'Copper')
    print('map_export.py',out.name,out.stat().st_size,flush=True)
