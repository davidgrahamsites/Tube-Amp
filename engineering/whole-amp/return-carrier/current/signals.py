"""Calculate equipotential responses on the 26 nonplane nets other than the two cap junctions."""
from cables import *


def run(thin,check):
    b,names,pads=build(thin)
    doc=basis([__file__],thin)
    arrays={}
    for k in sorted(names.keys()-HEAVY):
        refs=DRIVES[k].split() if k in DRIVES else sorted(pads[k])
        assert sorted(refs)==sorted(pads[k])
        for h in (.0625,.04):
            g,table=ports.response(b,names[k],refs,h)
            assert np.min(np.linalg.eigvalsh(g['terminal_ohm']))>0
            if h==.0625:coarse=g['terminal_ohm']
        g['coarse_ohm']=coarse
        doc['groups'][k]=g
        arrays[k]=table
        print('signals.py',thin,k,len(refs),len(table),round(np.max(np.diag(g['terminal_ohm']))*1000,5),flush=True)
    assert len(arrays)==26
    save('signal-'+('thin' if thin else 'nominal'),doc,arrays,check)


if __name__=='__main__':run('--thin'in sys.argv,'--check'in sys.argv)
