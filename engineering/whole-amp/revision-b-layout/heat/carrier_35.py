"""Check the 35 mA increment from the eight pilot cases over the complete supply matrix."""
from pathlib import Path
from collections import Counter
import json
import sys
import carrier_full as full
from carrier_full import r,check,limits,Supply

EXTRA=35
OUT=r.E/'carrier-35.json'


def run(folder,verify):
    supply=Supply(folder)
    direct=r.read(full.REFERENCE)
    base=r.read(full.DEST)
    assert all(direct['inputs'][n]==v for n,v in supply.inputs.items())
    assert direct['inputs'][Path(check.__file__).name]==r.sha(Path(check.__file__))
    assert base['inputs'][Path(full.__file__).name]==r.sha(Path(full.__file__))
    assert base['increment_mA']==30 and base['cases']==464 and not base['release']
    known={row['index']:row for row in direct['rows']if row['increment_mA']==EXTRA}
    assert set(known)==set(check.POINTS)
    jobs=full.groups(supply)
    table={}
    for number,group in enumerate(jobs,1):
        row=check.calculate(supply,group[0],EXTRA,verify)
        for i in group:
            old=base['rows'][i]
            assert i not in table and old['source_index']==group[0]
            assert old['tap']==row['tap'] and old['line_V']==row['line_V']
            assert abs(row['U6_out_A']-old['U6_out_A']-.005)<1.e-10
            assert row['digest']!=old['digest']
            q=dict(row,index=i)
            if i in known:assert known[i]==q
            table[i]=dict(q,source_index=group[0])
        if number<=8 or number%10==0 or number==len(jobs):
            print('carrier_35.py',number,len(table),group[0],row['positive_V'][0],row['rms_A'],flush=True)
    rows=[table[i] for i in range(464)]
    assert len({p['digest']for p in rows})==len(jobs)==336
    totals=check.summary(rows)
    thermal={}
    if totals['failed_input']==0:
        for tap in (120,220):
            side=[x for x in rows if x['tap']==tap]
            thermal[str(tap)]=dict(summary=check.summary(side),
                failures={s:dict(Counter(str(x['line_V'])for x in side if
                    max(x['temperatures_C'][s].values())>limits.LIMIT))for s in limits.SINKS})
    inputs={**base['inputs'],full.DEST.name:r.sha(full.DEST),Path(__file__).name:r.sha(Path(__file__))}
    data=dict(hardware_verified=False,release=False,inputs=inputs,increment_mA=EXTRA,
        original_direct_matches=len(known),cases=len(rows),decks=len(jobs),totals=totals,by_tap=thermal,rows=rows,
        method='Repeat the 35 mA pilot for all 464 conditions. Match the 30 mA group assignment. Check each original deck after restoring the positive load. Keep the four-tab heat calculation separate from chassis measurements.')
    if verify:assert r.read(OUT)==data
    else:
        tmp=OUT.with_suffix('.new')
        tmp.write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
        tmp.replace(OUT)
    print('carrier_35.py',totals,flush=True)


if __name__=='__main__':run(Path(sys.argv[1]),'--check'in sys.argv)
