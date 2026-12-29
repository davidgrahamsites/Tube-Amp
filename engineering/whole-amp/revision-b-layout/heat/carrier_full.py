"""Extend one U6 trial across all 464 supply cases. Reuse only electrically identical decks."""
import sys
from collections import defaultdict,Counter
from pathlib import Path
import json
import carrier_limits as check
from carrier_limits import r,limits,Supply

DEST=r.E/'carrier-full.json'
REFERENCE=r.E/'carrier-supply.json'
MA=30


def equal(a,b):
    return dict(a,index=None)==dict(b,index=None)


def groups(supply):
    ids=defaultdict(list)
    table=supply.source['rows']
    for i in [*check.POINTS,*range(len(table))]:
        group=ids[table[i]['digest']]
        if i not in group:group.append(i)
    assert len(ids)==336 and sum(map(len,ids.values()))==464
    for _,seq in ids.items():
        first=seq[0]
        for j in seq[1:]:
            # The routing name and case number may differ. The selected feeds, circuit and loads must match.
            for rows in [supply.currents['rows'],supply.limits['rows'],supply.meter['rows']]:
                assert equal(rows[first],rows[j]),(first,j)
            for k in ('digest','method','line_V','tap','path','U4_input_V','U5_input_V','watts',
                      'max_feed_A','raw_A','esr','precision_retries','delivered_load'):
                assert table[first][k]==table[j][k],(first,j,k)
    return list(ids.values())


def run(folder,check_only):
    supply=Supply(folder)
    pilot=r.read(REFERENCE)
    assert all(pilot['inputs'][name]==value for name,value in supply.inputs.items())
    assert pilot['inputs'][Path(check.__file__).name]==r.sha(Path(check.__file__))
    direct={z['index']:z for z in pilot['rows']if z['increment_mA']==MA}
    assert set(direct)==set(check.POINTS)
    cases=groups(supply)
    records={}
    errors=[]
    matches=0
    for n,g in enumerate(cases,1):
        i=g[0]
        try:row=check.calculate(supply,i,MA,check_only)
        except Exception as exc:
            if check_only:raise
            print('carrier_full.py rejection',i,type(exc).__name__,str(exc)[-320:],flush=True)
            errors.append(i)
            if len(errors)>5:raise
            continue
        for j in g:
            q=dict(row,index=j)
            if j in direct:
                assert q==direct[j]
                matches+=1
            records[j]=dict(q,source_index=i)
        if n%10==0 or n<=8 or n==len(cases):
            print('carrier_full.py',n,len(records),i,row['positive_V'][0],row['rms_A'],row['KCL_A'],flush=True)
    assert not errors,errors
    assert matches==len(direct)
    out=[records[i]for i in range(464)]
    assert len({x['digest']for x in out})==336
    totals=check.summary(out)
    thermal={}
    if totals['failed_input']==0:
        for tap in (120,220):
            side=[x for x in out if x['tap']==tap]
            thermal[str(tap)]=dict(summary=check.summary(side),
              failures={s:dict(Counter(str(x['line_V'])for x in side if
                         max(x['temperatures_C'][s].values())>limits.LIMIT))for s in limits.SINKS})
    manifest={**pilot['inputs'],REFERENCE.name:r.sha(REFERENCE),Path(__file__).name:r.sha(Path(__file__))}
    data=dict(hardware_verified=False,release=False,inputs=manifest,increment_mA=MA,original_direct_matches=matches,
             cases=len(out),decks=len(cases),totals=totals,by_tap=thermal,rows=out,
             method='Inject the same extra 30 mA through U6 in each previous supply condition. Reuse a solved row only after matching its input deck, integration method, reference rail results, current and circuit. Keep failed headroom cases separate from regulated heat estimates. The 70 C sink comparison uses four regulators only.')
    print('carrier_full.py',totals,thermal,flush=True)
    if check_only:assert r.read(DEST)==data
    else:
        temporary=DEST.with_suffix('.new')
        temporary.write_text(json.dumps(data,allow_nan=False,separators=(',',':'))+'\n')
        temporary.replace(DEST)


if __name__=='__main__':run(Path(sys.argv[1]),'--check'in sys.argv)
