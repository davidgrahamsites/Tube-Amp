"""Offline replay of the separate low-line correction, board feed and series LED option."""
import json
import sys
import logic
import logic_power
import loss_logic
import series
import feed
from records import D,W,E,F,read,digest,carrier

OUT=D/'evidence'
FILES=['logic_study.py','logic.py','logic_power.py','logic_offers.py','loss_logic.py',
    'series.py','feed.py','led_offers.py','cutoff.py','records.py','offers.py',
    'evidence/limits.json','evidence/logic_offers.json','evidence/led_offers.json',
    'evidence/offers.json','../control-margin/results.json','../control-recovery/results.json',
    '../control-recovery/parts.json','../return-duration/resistors.json','../bridge-support/offers.json',
    '../transition-fix/offers.json','../evidence/aux-currents.json','../evidence/aux-limits.json',
    '../evidence/bridge-budget.json','../evidence/carrier-load.json','../../simulation/return-mode-current.json',
    '../../revision-b-layout/evidence/carrier-full.json','../../revision-b-layout/evidence/carrier-35.json',
    '../../revision-b-layout/evidence/carrier-supply.json']


def sources():
    carrier()
    pins=read(F/'evidence/intent.json')
    for k,p in dict(R8='BENCH_15V MODE_BD',R9='BENCH_15V FAULTZ',R10='SD_CMD GND',
          R11='SD_CMD SDZ',R12='SDZ GND',R13='BENCH_15V MUTE_CMD',R14='MUTE_CMD MUTE',
          R15='MUTE GND',R16='MODE_BD GND',J4='BENCH_15V SD_CMD',J5='MUTE_CMD GND').items():
        assert list(pins[k]['pins'].values())==p.split()
    assert [pins['R'+str(k)]['value'] for k in range(8,17)]=='100k 100k 100k 100k 33k 22k 100k 43.2k 33k'.split()
    assert pins['U2']['pins']['1']=='MODE_BD'
    files=[(D/k).resolve()for k in FILES]+[E/'board-loads.json',E/'adjustment.json',
          F/'evidence/intent.json',F/'evidence/seal.json',F/'board/T05_Return.kicad_pcb']
    return {str(p.relative_to(W)):digest(p)for p in files}


def market():
    group={}
    for name in ('logic_offers.json','led_offers.json'):
        data=read(OUT/name)
        assert not any(data[k]for k in ('order','quotation','payment','Shanghai'))
        for r in data['rows']:
            assert r['model']==r['record']['productModel'] and len(r['sha'])==64
            group[r['record']['productCode']]=r
    active=dict(C19726=3,C861068=3,C394543=1,C2692789=2,C2692823=2)
    assert all(group[k]['total']>=q for k,q in active.items())
    assert group['C183332']['total']>=1 and group['C728603']['total']==0
    return dict(added_or_changed=active,retained='R15, combined with added 6.80 kΩ',
        display_CNY=sum(n*group[k]['display_CNY']for k,n in active.items()))


def reconcile(data):
    initial=read(D.parent/'control-margin/results.json')['cases']['B']['dc']
    prior=read(D.parent/'control-recovery/results.json')
    for k in logic.TAG:
        assert abs(data['static']['F']['14.25'][k]['min_high_V']-initial[k]['high_V'])<1e-12
        assert abs(data['static']['recovery']['14.25'][k]['min_high_V']-
            prior['options']['trial']['dc'][k]['high_V'])<1e-12
        for pf in (100,150):
            d=logic.clamp(k,logic.RECOVERY,pf)
            legacy=prior['trial'][str(pf)]['faces'][k]
            for key,v in [('high_uA','upper_uA'),('low_uA','lower_uA')]:
                assert abs(d[key]-legacy[v])<1e-9
    modes=read(feed.U/'aux-currents.json')['profiles']
    direct=read(feed.B/'carrier-supply.json')['rows']
    assert {k['increment_mA']for k in direct}=={0,25,30,35}
    return dict(mode=modes,row61=[dict(step_mA=r['increment_mA'],min_V=r['positive_V'][0])
        for r in direct if r['index']==61])


def collect():
    data=logic.compare()
    rows=feed.rows()
    base=feed.compare(rows)
    second=series.reduced_rows(rows)
    other=series.result(second)
    scaled=[dict(J2_V=r['J2_V'],drop_V=r['drop_V'],right_on=r['right_on'],
        add_U6_mA=r['addition_mA'])for r in other['comparisons']if r['case']=='reference']
    summary=dict(hardware_verified=False,release=False,operation_authorized=False,order=False,
        scope='Protection sensitivity only. No change to sealed T05-F, U6, control wiring or installed loads.',
        basis=sources(),supplier=market(),prior=reconcile(data),logic=data,loss=loss_logic.result(),
        power=logic_power.result(),voltages=base,held_feed_U6=feed.u6(base),
        series=other,held_feed_U6_series=feed.u6(scaled))
    return {'feed.csv':feed.csv_body(rows),'feed-series.csv':feed.csv_body(second),
       'logic.json':json.dumps(summary,indent=1,allow_nan=False)+'\n'}


if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in (['--save'],['--check']):raise SystemExit('Use --check or --save')
    for name,body in collect().items():
        path=OUT/name
        if sys.argv[1]=='--save' and (not path.exists() or path.read_text()!=body):
            temp=path.with_suffix('.part')
            temp.write_text(body)
            temp.replace(path)
        assert path.read_text()==body,name
        print(name,digest(path),path.stat().st_size)
