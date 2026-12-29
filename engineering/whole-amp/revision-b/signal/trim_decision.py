"""Compare fixed-wiper drift on the original five windings and the centered filter trial."""
from hashlib import sha256
from math import isclose
from pathlib import Path
import json

E=Path(__file__).resolve().parents[1]/'evidence'
SOURCES=(6,30,31,32,33)
GROUPS=('ordinary','selected','tight')


def margin(row):
    r=row['result']
    x=r['JR1']['fundamental_Vpk']
    lo,hi=r['window_Vpk']
    m=x-lo if row['direction']=='low' else hi-x
    assert lo<hi and isclose(m,r['signed_margin_V'],abs_tol=1.e-7)
    assert isclose(m,min(x-lo,hi-x),abs_tol=1.e-7)
    assert abs(row['fitted_Vrms']-6.92688)<.00006
    assert row['start_hash']!=row['after_hash']
    return m


def collect(rows):
    return dict(count=len(rows),inside=sum(margin(r)>=0 for r in rows),
        smallest_V=min(margin(r) for r in rows),largest_V=max(margin(r) for r in rows))


def main():
    hashes={}
    def read(name):
        f=E/(name+'.json')
        hashes[f.name]=sha256(f.read_bytes()).hexdigest()
        return json.loads(f.read_text())
    groups=[]
    all_rows=[]
    for source in SOURCES:
        spec=read('joint-lc-'+str(source))
        fixed=read('fixed-trim-'+str(source))
        assert fixed['source_index']==spec['source_index']==source
        rows=fixed['rows']
        assert len(rows)==(20 if source==6 else 12)
        all_rows.extend(rows)
        for plan in GROUPS:
            part=[r for r in rows if r['hz']==20000 and r['plan']==plan]
            assert len(part)==4
            for edge in ('low','high'):
                a,b=sorted((r for r in part if r['direction']==edge),key=lambda r:abs(r['bridge_db']-20))
                assert a['bridge_db']==20 and b['bridge_db']==(19.9 if edge=='low' else 20.1)
                for field in ('start_hash','leg_ohm','trim_ohm','inputs','RF_ohm','RG_ohm','corner'):
                    assert a[field]==b[field],field
            groups.append(dict(source_index=source,plan=plan,scenario=spec['scenario'],
                timing_pF=[round(v*1e12,5) for v in spec['cap_nominal'][5:7]],
                no_step=collect([r for r in part if r['bridge_db']==20]),
                with_step=collect([r for r in part if r['bridge_db']!=20])))
    summary={p:collect([x for x in all_rows if x['bridge_db']!=20 and x['plan']==p and x['hz']==20000])
             for p in GROUPS}
    assert len(all_rows)==68
    assert [summary[k]['inside'] for k in GROUPS]==[0,1,9]
    original=collect(all_rows)
    fine=read('fixed-fine')['trials']
    for f in fine:
        assert f['same_outcome'] and isclose(margin(f['trial']),f['at_2400_V'],abs_tol=1e-7)
        a=[r for r in all_rows if r['after_hash']==f['trial']['after_hash'] and r['hz']==f['trial']['hz']]
        assert a and isclose(margin(a[0]),f['at_1200_V'],abs_tol=1e-7)
    centered=read('trim-centered')
    rows=centered['rows']
    assert len(rows)==10 and centered['winding_index']==6
    edge_change=[]
    for side in ('low','high'):
        a,b=sorted((t for t in rows if t['hz']==20000 and t['plan']=='tight' and t['direction']==side),
            key=lambda t:t['result']['steps'])
        assert a['after_hash']==b['after_hash'] and a['result']['steps']==1200 and b['result']['steps']==2400
        assert margin(a)>0 and margin(b)>0
        edge_change.append(margin(b)-margin(a))
    tight=collect([r for r in rows if r['plan']=='tight'])
    ordinary=collect([r for r in rows if r['plan']=='selected'])
    assert tight['inside']==8 and ordinary['inside']==0
    assert centered['old_filter_connection']['loaded'][-1]['result']['normalized_delta_dB'][0]<-7
    out=dict(hardware_verified=False,release=False,automatic_selection=False,all_fixed=original,
        adverse_20k=summary,details=groups,refinement_delta_V=[a['change_V'] for a in fine],
        centered_tight=tight,centered_intermediate=ordinary,centered_change_V=edge_change,
        hashes={**hashes,Path(__file__).name:sha256(Path(__file__).read_bytes()).hexdigest()},
        scope='Use signed distances to the nearer side of the JR1 window. The nominal study has five separate winding assumptions. The centered study uses only source 6 and includes two resolution repeats. No capacitor or winding is approved.')
    (E/'trim-decision.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    print(original,summary,tight,ordinary)


if __name__=='__main__':
    main()
