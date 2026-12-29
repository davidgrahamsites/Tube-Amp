"""Retain nominal cases, tolerance changes and one shorted feed resistor separately."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
from itertools import product
import sys
import feed_point as point
from feed_point import dc,c
import dc_checks as controls

NAME='screen.json'
def group_cases():
    yield 'nominal','all',dc.configuration(controls.HEATER),(c.NOM,c.NOM)
    for ix,pair in enumerate(product((c.LOW,c.HIGH),repeat=2)):
        weak=dc.configuration(controls.UP,down=True,leak=1.e-5)
        strong=dc.configuration(controls.DOWN,pickups=True,leak=-1.e-5)
        yield f'aged_{ix}','low',weak,pair
        yield f'demand_{ix}','high',strong,pair
    # Intact reset pickups, two intact pass devices. Lower both feed values.
    for ix,pair in enumerate(((c.SHORT,c.LOW),(c.LOW,c.SHORT))):
        yield f'short_{ix}','single',dc.configuration(controls.UP,down=True,leak=1.e-5),pair

def study(title,subset,config,pair,prior):
    rows=controls.rows(subset)
    digest=sha256()
    tests=[]
    for i in range(len(rows)):
        if prior is None:
            z=point.evaluate(rows[i],config,pair)
            tests.append(z)
            code=z['deck']
        else:code=point.adapt(rows[i],config,pair)[-1]
        digest.update(bytes.fromhex(code))
    source=dict(rows=len(rows),subset=subset,feeds_ohm=list(pair),decks=digest.hexdigest(),
         heater_ohm=config['topology']['heater_divider_ohm'],extra_monitors=config['extra_monitors'],
         upward_A=config['upward_leakage'],low_reference_V=config['profiles']['low']['vref'])
    if prior is None:
        flags=Counter(k for z in tests for k in z['flags'])
        result=dict(**source,**point.extremes(tests),failures=dict(flags))
    else:
        assert all(prior[k]==v for k,v in source.items())
        result=prior
    assert result['regulator_min_A']==result['cases'][result['weak_regulator']]['regulator_A']
    assert result['min_cathode_A']==min(z['cathode_A']for z in result['cases'][result['weak_cathode']]['references'])
    assert result['max_kcl_A']<point.KCL
    print('screen.py',title,len(rows),round(result['regulator_min_A']*1000,5),
         round(result['min_cathode_A']*1.e6,4),result['failures'],flush=True)
    return result

def sources():
    files=[Path(__file__),Path(point.__file__),Path(c.__file__),c.STORE/'stock.json',
           dc.HD/'sources/ATL431A_TRANS.LIB']
    result=dict(**controls.roots(),**{p.name:c.ph.sha(p)for p in files})
    assert len(result)==len(files)+len(controls.roots())
    return result

def inspect(verify):
    before=sources()
    existing=c.ph.read(c.STORE/NAME)['groups']if verify else {}
    groups={}
    for title,subset,config,pair in group_cases():
        groups[title]=study(title,subset,config,pair,existing[title]if verify else None)
    assert before==sources()
    assert sum(r['rows']for r in groups.values())==6000
    doc=dict(**c.FALSE,source=before,groups=groups,total=sum(r['rows']for r in groups.values()),
          steady_comparisons_clear=not any(r['failures']for r in groups.values()),
          open_feed_qualified=False,extra_ground_load=False)
    c.write(NAME,doc,verify)
    return doc

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    if '--preview'in sys.argv:
        rows=list(group_cases())
        print('screen.py',len(sources()),'sources',sum(len(controls.rows(sel))for _,sel,q,r in rows))
        for k,sel,config,pair in (rows[0],rows[1],rows[8],rows[-1]):
            choices=controls.rows(sel)
            for row in [min(choices,key=lambda x:x['regulator_current_A']),
                        min(choices,key=lambda x:x['differential_V'])]:
                out=point.evaluate(row,config,pair)
                print(k,pair,out['regulator_A'],min(z['cathode_A']for z in out['references']),out['flags'])
    else:
        doc=inspect('--check'in sys.argv)
        print('screen.py',doc['total'],doc['steady_comparisons_clear'])
