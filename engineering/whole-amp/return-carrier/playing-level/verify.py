"""Check all electronics receipts. Keep calculated pulse levels separate from simulation."""
from loaded import *
from itertools import product

def get(tag):
    obj=read(E/(tag+'.json'))
    assert obj['hold'] and not obj['release'] and not obj['hardware_verified']
    for name,expected in obj['files'].items():
        assert sha(WHOLE/name)==expected,name
    return obj


def check():
    data=board()
    original=get('original')
    assert len(original['rows'])==6 and len(original['Hz'])==1399
    ref=get('direct')['rows']
    assert len(ref)==10 and all(len(r['points'])==6 for r in ref)
    assert sum('drawing_start' in r for r in ref)==3
    modes=[('nominal','fit'),*product(ENDPOINTS,('fit','held'))]
    expected=set(product(modes,PRESENCE,STATES))
    results=[]
    methods=get('differential')
    assert len(methods['rows'])==6 and len(methods['controls'])==2
    for c in methods['controls']:
        assert max(abs(np.array(c['error_V'])))<.003
        assert c['check_error_V']<1.e-8
    for bank,tone,volts,count in ((783,'tone','strong',12),(781,'adjust','refit',6),(780,'limit','margin',2)):
        source_doc=get(tone)
        assert source_doc['board']==data[2]
        assert source_doc['points_Hz']==list(POINTS)
        for m,prior in enumerate(source_doc['prior']):
            _,meta,stamp=source(m)
            assert prior['sha256']==stamp and prior['transient']==meta['fixture']
        rows=source_doc['rows']
        assert len(rows)==30 and {((r['case'],r['condition']),r['presence_ohm'],r['state'])for r in rows}==expected
        assert len({r['deck'] for r in rows})==30
        assert max(abs(r['fit_Vrms']-TARGET)for r in rows)<1.e-6
        assert max(abs(r['worst']['20000']['dB'])for r in rows)<.5
        assert sum('H_control'in r for r in rows)==5
        assert max(r['H_control']['max_dB']for r in rows if 'H_control'in r)<.0004
        for r in rows:
            s,=[u for u in original['rows']if all(r[k]==u[k]for k in ('state','presence_ohm'))]
            for key,d in r['delta_dB'].items():
                assert max(abs(20*np.log10(np.array(r['at_points'][key])/s['at_points'][key])-d))<1.e-9
            deck=fixture(data,r['case'],r['condition'],r['trim_ohm'],bank=(1198,bank))
            assert fingerprint(variant(deck,r['presence_ohm'],r['state']))==r['deck']
        strong=get(volts)['rows']
        assert len(strong)==count
        for row in strong:
            assert row['bridge_rail_room_V']>0
            assert row['margin_V'] is None or row['margin_V']>0
            assert row['source_Vpk']==.1 or row['limits']==LIMITS[str(row['Hz'])]
            case=row['case']
            t={r['trim_ohm']for r in rows if r['case']==case}
            assert t=={row['trim_ohm']}
            if bank==783 and row['steps']==1200:
                coarse,=[x for x in strong if x['case']==case and x['Hz']==20000 and x['steps']==600]
                assert abs(coarse['margin_V']-row['margin_V'])<.0005
        if bank in (781,783):
            result=get(f'switch-heavier-{bank}-10')
            assert not result['completed'] and result['stop_s']<1.e-6
            assert 'Timestep too small' in result['failure']
        pair=[]
        for case in ENDPOINTS:
            x,=[r for r in strong if r['case']==case and r['steps']==1200]
            row,=[r for r in methods['rows'] if r['case']==case and r['Cg_pF']==bank]
            assert row['check_error_V']<1.e-8 and row['deck']==x['deck']
            avg=x['values']['fx_return']['fund']
            y=avg*row['ratio']
            lo,hi=LIMITS['20000']
            pair.append(dict(case=case,average_Vpk=avg,margin_V=x['margin_V'],
                             source_ratio=row['ratio'],estimate_Vpk=y,estimate_margin_V=min(y-lo,hi-y)))
        results.append(dict(bank_pF=bank,cases=pair,
             worst={k:max((r['worst'][k]for r in rows),key=lambda x:abs(x['dB'])) for k in ('5000','10000','20000')},
             ranges_dB={str(hz):[op(r['delta_dB']['fx_return'][i]for r in rows)for op in [min,max]]
                     for i,hz in enumerate(POINTS)}))
    print(json.dumps(results,indent=1))
    paths=sorted(p for p in E.glob('*.json') if p.name!='summary.json')
    return dict(report([Path(__file__),*paths]),cases=results,completed_K_switching=0,
                method='Multiply cycle 18 voltage by the source fundamental ratio. Estimate only.')


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--check'],['--save'])
    store('summary',check())

