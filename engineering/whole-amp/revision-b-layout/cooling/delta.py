"""Compare +30 and +35 mA at fixed supply indices. Read saved records only."""
import argparse
import csv
from hashlib import sha256
import io
import json
from archive import HERE
from full import CASES, pack
from full_input import direct, study
from network import TABS
from full_parts import CAPS, forward, reservoir
from delta_sources import collect, INC
from delta_thermal import TAPS, compare_run, validated

RESULT = HERE/'evidence/step35.json'
TABLE = HERE/'evidence/step35.csv'


def supply(rows):
    """Preserve the line and index of each extremum."""
    def item(field,numeric,select):
        r=select(field,key=numeric)
        return dict(index=r['index'],line_V=r['line_V'],value=numeric(r))
    by_tap={}
    for tap in TAPS:
        subset=[r for r in rows if r['tap']==tap]
        by_tap[str(tap)]=dict(rows=len(subset),decks=len({q['digest'] for q in subset}),
            min_positive_V=item(subset,lambda r:r['positive_V'][0],min),
            min_negative_V=item(subset,lambda r:r['negative_magnitude_V'][0],min),
            U6_margin_V=item(subset,lambda r:r['headroom_V']['U6'],min),
            max_U6_W=item(subset,lambda r:r['upper_W']['U6'],max),
            max_winding_A=item(subset,lambda r:r['rms_A'],max))
    return by_tap


def operating_points(u, rows):
    modes={}
    for r in rows:
        q=u['loads']['rows'][r['index']]
        item=dict(out_A=r['U6_out_A'],preload_A=q['preload_U6_A'],ground_A=q['ground_A']['U6'])
        assert modes.setdefault(q['mode'],item)==item
    return {k:dict(v,count=sum(x['mode']==k for x in rows)) for k,v in modes.items()}


def changes(rows, previous, current):
    result={}
    for tap in TAPS:
        indices=[i for i,r in enumerate(rows) if r['tap']==tap]
        differences={}
        for key in ('min_positive_V','min_negative_V','U6_margin_V','direct_U6_W','rms_A',
                    'target_full_U4_C','restricted_full_U6_C','primary_0.2_U4_C',
                    'primary_0.2_U6_C','C201_total_W','C208_total_W'):
            values=[(float(current[i][key])-float(previous[i][key]),rows[i]['index']) for i in indices]
            differences[key] = {name:dict(delta=value,index=index) for name,(value,index) in
                                (('min',min(values)),('max',max(values)))}
        result[str(tap)] = differences
    return result


def compare(pilot=False):
    old,u,pair,records,budgets,fit,inputs=collect(pilot)
    output=dict(release=False,hardware_verified=False,scope='pilot' if pilot else 'all',
                cases=len(pair[0]),inputs=inputs,trial=old['trial'],physical=fit,return_budget=budgets,
                mounting_K_W={k:{r:old['device'][k][r] for r in TABS}
                                    for k in ('contact_K_W','junction_to_case_K_W')},
                by_increment_mA={})
    tables=[]
    previous=CASES.read_bytes()
    for increment,rows,record in zip((30,INC),pair,records,strict=True):
        matched=validated(u,rows,increment)
        summary=direct.summarize(matched)
        totals=old['probes']['totals'][str(increment)] if pilot else record['totals']
        assert totals['rows']==summary['count'] and totals['failed_input']==0
        for key in ('min_positive_V','min_negative_V'):
            study.same(summary[key],totals[key])
        study.same(summary['rms_A'],totals['max_rms_A'])
        study.same(summary['max_U6_W'],totals['upper_W']['U6'])
        heat,table=compare_run(old,u,rows,matched,record)
        caps={k:[reservoir(row,row['meter'],k) for row in rows] for k in CAPS}
        diodes,_=forward([r['meter'] for r in rows])
        payload=pack(rows,matched,table,caps,diodes)
        if increment==30:
            if pilot:
                previous=b'\n'.join([previous.splitlines()[j] for j in [0]+[q['index']+1 for q in rows]])+b'\n'
            assert payload==previous, 'The +30 mA reference no longer replays'
        tables.append(list(csv.DictReader(io.StringIO(payload.decode()))))
        output['by_increment_mA'][str(increment)]=dict(electric=supply(rows),direct=summary,heat=heat,
            operating_points=operating_points(u,rows),
            capacitor={k:{v:max(entries,key=lambda r:r[v]) for v in ('total_W','rms_A','raw_span_V')}
                       for k,entries in caps.items()},csv_sha256=sha256(payload).hexdigest())
    output['matched_changes']=changes(pair[1],*tables)
    return output,payload


def main():
    if not __debug__:
        raise RuntimeError('Use the unoptimized interpreter for the source and model checks.')
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--pilot',action='store_true',help='Replay eight saved points without writing files')
    mode.add_argument('--save',action='store_true',help='Write the new comparison only')
    mode.add_argument('--verify',action='store_true',help='Check saved comparison byte for byte')
    args=p.parse_args()
    result,table=compare(args.pilot)
    data=(json.dumps(result,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    if not args.pilot:
        for path,raw in ((TABLE,table),(RESULT,data)):
            if args.save:
                path.write_bytes(raw)
            elif path.read_bytes()!=raw:
                raise SystemExit('Review changed inputs for '+str(path))
    print('Compared',result['cases'],'conditions at each step','without writing' if not args.save else 'and saved')
    for step,s in result['by_increment_mA'].items():
        thermal=s['heat']
        print(step,'mA positive V',s['direct']['min_positive_V'],'U6 W',s['direct']['max_U6_W'])
        for tap in ('120','220'):
            base=thermal['restricted']['0.0']['board'][tap]
            print(tap,'V',base['peak_C'],base['ref'],base['index'],'over',base['over'],
                  'primary bound',thermal['primary']['interval']['bound_by_tap_C'][tap])


if __name__=='__main__':
    main()
