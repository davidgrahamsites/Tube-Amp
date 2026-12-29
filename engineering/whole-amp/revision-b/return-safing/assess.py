"""Recheck the sealed board and compare a separate passive and optical trial. Offline only."""
import json
import sys
from pathlib import Path
import charge
import bias
import cutoff
import loading
import records
import trial
import resistor_fit
from records import D,E,F,W,read,digest,carrier

OUT=D/'evidence/limits.json'


def collect():
    fits,levels,limits,boards,sources=carrier()
    old=read(D.parent/'control-rail/evidence.json')
    prices=D/'evidence/offers.json'
    offers=read(prices)
    assert not any(offers[k]for k in ('quotation','payment','Shanghai','order','hardware_verified','release'))
    for r in offers['rows']:
        assert len(r['sha'])==64 and r['record']['productModel']==r['model']
        assert r['page'].startswith('https://item.szlcsc.com/')
    orders={r['record']['productCode']:r for r in offers['rows']}
    relevant={'C156331':1,'C83528':1,'C2868382':2,'C85047':3,'C719745':2,'C719569':2}
    for code,qty in relevant.items():
        assert orders[code]['total']>=qty
    subtotal=sum(orders[c]['display_CNY']*n for c,n in relevant.items())
    sources.extend([prices,D.parent/'bridge-support/offers.json',D.parent/'transition-fix/offers.json',
       D.parent/'return-duration/resistors.json'])
    sources.extend(D/(name+'.py')for name in ('assess','records','bias','charge','cutoff','loading','variation',
                                 'fitted','calibration','population','trial','resistor_fit','offers'))
    return dict(hardware_verified=False,operation_authorized=False,release=False,order=False,quote=False,
       scope='T05-F mathematical comparison only. The source drawings and operating controls stay unchanged.',
       sources={str(q.relative_to(W)):digest(q)for q in sources},part_count=relevant,
       active_positions_CNY=subtotal,power=cutoff.result(),budget=cutoff.budget(old),
       bias=bias.result(),charge=charge.result(),loading=loading.result(fits,levels,limits),
       selection=trial.run(fits,levels,limits,boards),
       alternate=resistor_fit.run(fits,levels,limits,boards))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions are required')
    data=collect()
    body=json.dumps(data,indent=1,allow_nan=False)+'\n'
    if sys.argv[1:]==['--save']:
        tmp=OUT.with_suffix('.part')
        tmp.write_text(body)
        tmp.replace(OUT)
    elif sys.argv[1:]!=['--check']:raise SystemExit('Use --save or --check')
    assert body==OUT.read_text()
    print('sources',len(data['sources']),'active positions',data['active_positions_CNY'])
    print('population',data['selection']['full']['cases'],'cold target',data['selection']['full']['target'])
    for x in data['selection']['summary']:print(x['error'],x['wiper_error_ohm'],x['low_high_mV'])
