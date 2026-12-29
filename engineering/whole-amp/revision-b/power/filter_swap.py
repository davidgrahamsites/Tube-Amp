"""Compare the return feedback capacitor at one unchanged gain, drive and warm state."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
import guard_rating as g
from guard_rating import c,p,off
from rating_source import check_base,digest
from rating_windows import E,read,sha,pair,common
from steady_limits import identify

KEY='filter1470'
ORIGINAL='Clpfb sumlp eq2_out 1.5n'
NEW='Clpfb sumlp eq2_out 1.47n'


def model(folder,line,loop):
    data=g.guarded(folder,line,loop)
    check_base(data)
    result=p.parallel.change(data,ORIGINAL,NEW)
    assert result.replace(NEW,ORIGINAL)==data and result.count(NEW)==1
    return result


def run(folder,line,preview=False):
    reference=E/f'combined-offCguard-{line}.json'
    ident=identify()[line]
    assert sha(reference)==ident['origin']
    previous=read(reference)
    mv=previous['drive_mVpk']
    seed=previous['runs'][-1]['initial_slow_nodes_V']
    extra=tuple(q for q in g.model.NODES+g.NAMES if q not in p.LATE+p.rated.NODES)
    with patch.dict(c.OPTIONS,{KEY:g.model.VERSIONS['C']}),patch.object(c,'NET',g.model.trial_input),\
         patch.object(p,'net',model),patch.object(p,'capture',g.measure),\
         patch.object(p,'LATE',p.LATE+extra),patch.object(p.rated,'run_transient',off.checked):
        d=model(folder,line,KEY)
        assert digest(d,mv,seed)==ident['sha256']['filter']
        assert digest(d.replace(NEW,ORIGINAL),mv,seed)==ident['sha256']['resistor']
        if preview:return
        rows=[p.analyze(folder,line,mv,seed,count,loop=KEY) for count in (128,256)]
    assert pair(rows,mv)==ident['sha256']['filter']
    trial=c.r.assess(*rows)
    checks=common([q['steady_winding_sensor'] for q in rows],line)
    changes=[]
    for new,old in zip(rows,previous['runs'][-2:],strict=True):
        assert old['initial_slow_nodes_V']==new['initial_slow_nodes_V']==seed
        earlier,later=[z['steady_winding_sensor']['stress'][-1] for z in (old,new)]
        delta={n:later[n]['rms']-earlier[n]['rms'] for n in ('fx_return','mix_out','external_send','speaker')}
        first,last=[z['last_four_100ms'][-1] for z in (old,new)]
        changes.append(dict(delta_Vrms=delta,steps=new['steps_per_cycle'],base_W=first['power_W'],
                     change_W=last['power_W']-first['power_W'],change_THD_points=last['distortion_pct']-first['distortion_pct']))
    result=dict(line_V=line,input_mVpk=mv,hardware_verified=False,release=False,changes=changes,
        scope='Isolate 1500 to 1470 pF at the original 820 pF, R909 and drive. No additional charge path. This 1 kHz comparison cannot replace the separate 20 kHz and drift trials.',
        hashes={**g.HASHES,**{q.name:sha(q) for q in (Path(__file__),E/'output-source.json',reference)}},
        current=checks,checks=trial,runs=rows)
    print('filter_swap.py',line,changes,trial['upper_error_W'],flush=True)
    (E/f'filter-swap-{line}.json').write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':
    from speaker_cases import choose
    run(Path(sys.argv[1]),choose(sys.argv[2]),sys.argv[3:]==['--preview'])
