"""Compare C601 pairs at the same terminals and step on each drawing before using any difference."""
from probe import *
from entry_grid import stamp
STEPS=(.075,.05,.0375,.025,.01875,.0125,.01,.0075)
TAGS=('PA_RETURN_TO_MIX','IN_AC')


def compute():
    before,after=[finish(load_board(x)) for x in (PRE,ROOT/NAME)]
    inputs=stamp()
    ref=read(A/'reverb-foil.json')['groups']
    moved=read(E/'probes.json')['groups']
    item={}
    for k in TAGS:
        r=ref[k]
        path=[]
        for h in STEPS:
            task=(k,r['source'],r['sink'],k,.01,h,None,r['method'])
            rows=[analyze('reverb',b,task)for b in (before,after)]
            assert all(not x['warnings']and x['residual']<1.e-6 for x in rows)
            l,u=[v['mohm']for v in rows]
            print('sensitivity.py',k,h,round(l,7),round(u,7),round(u-l,7),flush=True)
            path.append(dict(h_mm=h,prior_mohm=l,new_mohm=u,delta_mohm=u-l,residuals=[x['residual']for x in rows]))
            if h==.075:
                assert abs(l-r['mohm'])<1.e-5 and abs(u-moved[k]['mohm'])<1.e-5
        item[k]=dict(source=r['source'],sink=r['sink'],sweep=path)
    return dict(**inputs,job=sha(Path(__file__)),prior_probe=sha(A/'reverb-foil.json'),new_probe=sha(E/'probes.json'),
                data=item,ampere=.01,barrel_um=15)


if __name__=='__main__':
    assert __debug__
    data=compute()
    dest=E/'steps.json'
    if '--check'in sys.argv:
        from pickup import compare
        compare(data,read(dest))
    else:dest.write_text(json.dumps(data,indent=1,sort_keys=True,allow_nan=False)+'\n')
