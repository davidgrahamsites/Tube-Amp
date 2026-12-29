"""Reproduce the 40 original LTspice CB-183 conditions without changing the originals."""
from concurrent.futures import ThreadPoolExecutor
from u5_spice import Path,ROOT,HISTORY,card,json,old,sys


def main(folder):
    model=card(folder)
    def one(reference):
        keys='series_devices fault bus_V load_A'.split()
        args=tuple(reference[k] for k in keys)
        row=old.simulate(model,args)
        assert row['completed'] and row['deck_sha256']==reference['deck_sha256'],args
        diff={k:abs(row[k]-reference[k]) for k in ('pre','final','peak','reverse_V','junction_A','junction_J')}
        print(args,diff['peak'],flush=True)
        return dict(result=row,absolute_deltas=diff)
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(one,HISTORY['cases']))
    result=dict(hardware_verified=False,card_sha256=old.MODEL_SHA,original_cases=40,
       max_abs_delta={k:max(r['absolute_deltas'][k] for r in rows) for k in rows[0]['absolute_deltas']},rows=rows)
    assert len(rows)==40
    print(result['max_abs_delta'])
    (ROOT/'evidence/u5-lt.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]))
