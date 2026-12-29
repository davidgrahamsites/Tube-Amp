"""Full-response check plus 20 kHz time-domain verification of each secondary trim."""
import sys,json
from circuit import k, trim_at, net, E, strong
from recipes import get
from audio import compare


def burst(tag,case):
    p,cf,cg=get(tag)
    t=trim_at(p,case,cg,cf)
    d=k.variant(net(p,case,'held',t,cg,cf),12500,'active')
    row=strong.one(d,20000,1200,1.35)
    return dict(case=case,tag=tag,trim_ohm=t,cf=cf,cg=cg,net=k.fingerprint(d),
                simulation=row,hardware_verified=False,release=False)


if __name__=='__main__':
    assert __debug__
    for tag in sys.argv[1:]:
        assert tag in ('center','lower','upper')
        for case in k.ENDPOINTS:
            row=burst(tag,case)
            (E/(tag+'-'+case+'-edge.json')).write_text(json.dumps(row,indent=1,allow_nan=False)+'\n')
            print(tag,case,row['simulation']['margin_V'],flush=True)
        (E/(tag+'-ac.json')).write_text(json.dumps(compare(tag),allow_nan=False,indent=1)+'\n')
