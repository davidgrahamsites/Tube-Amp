"""Give the board solver the finest paired C601 losses and retain the ground pilot."""
from probe import *
import hashlib

def rows():
    pcb,new,changed=match()
    thin=finish(pcb)
    s=read(E/'steps.json')
    r=read(E/'probes.json')
    assert s['new_probe']==sha(E/'probes.json')and s['pcb_hash']==r['pcb_hash']==sha(ROOT/NAME)
    assert new==r['copper']and r['probes']==sha(HERE/'probe.py')and s['job']==sha(HERE/'sensitivity.py')
    assert read(E/'project.json')['candidate'][str(NAME)]==sha(ROOT/NAME)
    assert r['base']==sha(A/'reverb-foil.json')
    assert not set(read(A/'reverb-ports.json')['groups']).intersection(changed)
    newfoils=r['groups']
    from unittest.mock import patch
    import tie
    # Confirm the physical strip used by the earlier pilot is identical at both file locations.
    ref=tie.strip(thin)
    with patch.object(tie,'pcb',lambda tag:ROOT/NAME):
        assert tie.strip(thin).geom.equals(ref.geom)
    for k in changed:
        if k=='GND':continue
        spec=s['data'][k]
        last=spec['sweep'][-1]
        assert abs(last['h_mm']-.0075)<1.e-7
        job=(k,spec['source'],spec['sink'],k,.01,last['h_mm'],None,newfoils[k]['method'])
        print('entry_tables.py',k,last['h_mm'],flush=True)
        q=newfoils[k]=analyze('reverb',thin,job)
        assert not q['warnings']and q['residual']<1.e-6 and abs(last['new_mohm']-q['mohm'])<.00001
    paths=[A/'reverb-foil.json',A/'reverb-ports.json',A/'reverb-ports.npz',Path(__file__),HERE/'probe.py',HERE/'sensitivity.py',
           E/'steps.json',E/'project.json',E/'probes.json',L/'current/tie.py']
    return dict(pcb_hash=sha(ROOT/NAME),base=sha(PRE),input_files={str(k.relative_to(L)):sha(k)for k in paths},
        groups=newfoils,identity_checked=57,unchanged=54,**HOLD)


if __name__=='__main__':
    assert __debug__
    result=rows()
    f=E/'thermal-paths.json'
    if '--check'in sys.argv:
        from pickup import compare
        compare(read(f),result)
    else:f.write_text(json.dumps(result,sort_keys=True,allow_nan=False)+'\n')
    print('entry_tables.py',[(k,q['mohm'])for k,q in result['groups'].items()])
