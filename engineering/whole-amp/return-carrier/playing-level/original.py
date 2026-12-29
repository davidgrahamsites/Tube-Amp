"""Rebuild the former loaded PA340 comparator in its own process."""
import sys
from hashlib import sha256
from bench import *
old=sys.path[:]
try:
    sys.path.insert(0,str(WHOLE/'tools'))
    import check_loaded_return_mix as mix
finally:
    sys.path[:]=old


def run():
    rows=[]
    cache=read(SIM/'mable-parallel-108-rating.json')['vendor_model_sha256']
    for path,key in [('sic','SiC'),('US1G','US1G'),('tlv','TLV9152')]:
        assert sha(MODEL/path)==cache[key]
    for state in STATES:
        base=mix.netlist(str(MODEL/'sic'),str(MODEL/'US1G'),6600,42.26,0,0,state,1000)
        base=mix.change(base,'RBLEED port 0 1meg','RBLEED port 0 680k')
        if state=='active':
            assert sha256(base.encode()).hexdigest()==read(SIM/'return-upper-band.json')['native_deck_sha256']
        for r in PRESENCE:
            net=variant(base,r,state)
            print(state,r,flush=True)
            wave,dc=sweep(net)
            idx=np.searchsorted(GRID,POINTS)
            out=wave['fx_return']/wave['tip']
            rows.append(dict(state=state,presence_ohm=r,deck=fingerprint(net),dc=dc,
                 ratio=[out.real.tolist(),out.imag.tolist()],
                 at_points={n:abs(v[idx]/wave['tip'][idx]).tolist() for n,v in wave.items()}))
    return dict(report([Path(__file__),Path(mix.__file__),SIM/'return-upper-band.json',
                        SIM/'mable-parallel-108-rating.json']),Hz=GRID.tolist(),points_Hz=POINTS,rows=rows)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--check'],['--save'])
    store('original',run())

