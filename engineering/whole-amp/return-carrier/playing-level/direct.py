"""Repeat the governing frequencies directly. Compare the existing drawing start."""
from loaded import *
FREQ=(80,1000,5000,10000,16350,20000)


def direct(d):
    sp.logs.clear()
    sp.load(d)
    try:
        sp.cmd('op')
        sp.cmd('save v(fx_return) v(tip) v(pedal) v(k_eqmid) v(k_eq_out) v(k_linp) v(k_linn)')
        answer=[]
        for hz in FREQ:
            sp.cmd(f'ac lin 1 {hz} {hz}')
            v=lambda node:sp.vector(f'v({node})')[0]
            assert abs(v('pedal')-1)<1e-8
            answer.append(dict(hz=hz,gain=abs(v('fx_return')/v('tip')),
                         jr1_Vrms=abs(v('fx_return'))*.1/np.sqrt(2),
                         eqmid_mVpk=abs(v('k_eqmid'))*100,
                         filter_Vpk=abs(v('k_eq_out'))*.1,
                         lin_Vpk=abs(v('k_linp')-v('k_linn'))*.1))
        return answer
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def controls():
    data=board()
    rows=read(E/'tone.json')['rows']
    org=read(E/'original.json')['rows']
    result=[]
    for row in rows:
        case=row['case']
        if (row['presence_ohm'],row['state']) not in ((25000,'muted'),(12500,'active')):continue
        presence,mode=row['presence_ohm'],row['state']
        d=variant(fixture(data,case,row['condition'],row['trim_ohm']),presence,mode)
        assert fingerprint(d)==row['deck']
        rec=direct(d)
        ref,=[r for r in org if (r['presence_ohm'],r['state'])==(presence,mode)]
        z=np.array(ref['ratio'][0])+1j*np.array(ref['ratio'][1])
        for x in rec:
            idx=int(np.searchsorted(GRID,x['hz']))
            delta=20*np.log10(x['gain']/abs(z[idx]))
            x['dB']=delta
            if x['hz'] in POINTS:
                j=POINTS.index(x['hz'])
                assert abs(delta-row['delta_dB']['fx_return'][j])<1.e-7
            else:
                assert abs(delta)<=abs(row['worst']['20000']['dB'])+1.e-7
        entry=dict(deck=row['deck'],case=case,condition=row['condition'],state=mode,
                   presence_ohm=presence,points=rec)
        if mode=='active' and row['condition']=='fit':
            start=variant(fixture(data,case,'fit',2091.),presence,mode)
            res=direct(start)[1]
            entry['drawing_start']=dict(ohm=2091,deck=fingerprint(start),
                           error_dB=20*np.log10(res['jr1_Vrms']/TARGET),**res)
            print(case,entry['drawing_start']['jr1_Vrms'],entry['drawing_start']['error_dB'],flush=True)
        result.append(entry)
    return dict(report([Path(__file__),HERE/'loaded.py',E/'tone.json',E/'original.json',
                        WHOLE/'revision-b/drawings/main_loop.py']),rows=result)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--check'],['--save'])
    store('direct',controls())

