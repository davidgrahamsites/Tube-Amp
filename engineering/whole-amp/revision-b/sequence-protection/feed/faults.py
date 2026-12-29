"""Separate the broken string from the optional parallel mates."""
from pathlib import Path
import itertools,sys
import screen
from screen import controls,dc,c,point
import paired_bodies as parts

def opens():
    records=[]
    for raw,cold,side,break_ohm in itertools.product((320,380,550),(False,True),range(2),(1.e10,1.e12)):
        x,=[row for row in controls.rows('single')if row['raw_V']==raw and row['cold']==cold
            and row['profile']=='nominal' and row['sensitivity_index']==0 and row['cutoff_ohm']==.001
            and row['resistance_ohm']==96900]
        pair=[c.NOM,c.NOM]
        pair[side]=break_ohm
        r=point.evaluate(x,dc.configuration(controls.HEATER),pair)
        # Preserve the electrical stops. The surrogate is no longer in regulation.
        assert {'cathode_low','regulator','reference'}<=set(r['flags'])
        records.append(r)
    assert len(records)==24 and len(set(r['deck']for r in records))==24
    source=screen.sources()
    source[Path(__file__).name]=c.ph.sha(Path(__file__))
    return dict(**c.FALSE,sources=source,failures=len(records),probes=records,
         worst_min_A=min(r['regulator_A']for r in records),best_min_A=max(r['regulator_A']for r in records))

def plans():
    raw=c.ph.read(c.STORE/parts.FILE)
    assert parts.build(raw['catalog'])==raw
    high=[int(round(v))for v in raw['healthy_ohm']]
    short=round(raw['after_short_ohm'][0])
    opened=round(raw['after_open_ohm'][1])
    assert [*high,short,opened]==[182000,218000,136500,272500]
    for side in range(2):
        weak=[high[0]]*2
        weak[side]=short
        high_R=[high[1]]*2
        high_R[side]=opened
        yield f'short_{side}',dc.configuration(controls.UP,down=True,leak=1.e-5),weak
        yield f'open_{side}',dc.configuration(controls.DOWN,pickups=True,leak=-1.e-5),high_R

def compare(verify):
    name='paired-failures.json'
    earlier=c.ph.read(c.STORE/name)['groups']if verify else {}
    records={}
    for key,config,pair in plans():
        records[key]=screen.study(key,'single',config,pair,earlier[key]if verify else None)
    files=[Path(__file__),Path(parts.__file__),c.STORE/parts.FILE,c.STORE/'broken.json']
    source=dict(**screen.sources(),**{f.name:c.ph.sha(f)for f in files})
    count=sum(r['rows']for r in records.values())
    assert count==1440 and len(source)==len(screen.sources())+len(files)
    c.write(name,dict(**c.FALSE,sources=source,groups=records,total=count,
            failures=any(r['failures']for r in records.values())),verify)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    d=opens()
    c.write('broken.json',d,'--check'in sys.argv)
    print('faults.py',d['failures'],d['worst_min_A'],d['best_min_A'])
    if '--preview'in sys.argv:
        print([(k,pair)for k,conf,pair in plans()])
    else:compare('--check'in sys.argv)
