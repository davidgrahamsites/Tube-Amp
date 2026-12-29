"""Recover the exact warm circuit text independently. Do not call the solver."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
from rating_windows import E,LINES,sha,read
import guard_rating as g
from guard_rating import c,p
import loaded_guard as speaker
import zero_charge


def driven(base,mv,seed):
    d=p.parallel.hot.hot.driven_deck(base,mv)
    assert 'mid' in seed
    ic='.ic '+' '.join(f'v({name})={volts:.15g}' for name,volts in seed.items() if name!='mid')
    d=p.parallel.change(d,p.rated.one_line(d,'.ic '),ic)
    return p.parallel.change(d,'Vdrive_env envelope 0 PWL(0.00000000 0 0.40000000 0 0.50000000 1)',
                                'Vdrive_env envelope 0 PWL(0 0 .004 1)')


def digest(d,mv,seed):
    return p.parallel.fixture_hash(driven(d,mv,seed))


def check_base(d):
    cards=('C22 PI_P1 PI_P2 270p','Cfb OT_4 NFB_NODE 22p','Rstop9 pend 0 12000',
           'Rsnub OT_4 snub 4.7','Csnub snub 0 2200n','R31 OT_4 NFB_NODE 100000.0',
           'R41 screen_limited EL34_SA 1874','R42 screen_limited EL34_SB 1874',
           'Rtrim bias_out bias_min 21000','Rloop_909 0 loop_n89 7851.1092544078',
           'CblockA CL_P1 grade_half 220n','CblockB grade_half tone_feed 220n',
           'Clpfb sumlp eq2_out 1.5n','Clpg pluslp eqmid 820p','CCABLE INPUT 0 470p',
           'Bfallback b_screen 0 I=max(0,V(b_screen)-10)/78400',
           'Boldmonitor b_screen 0 I=max(0,V(b_screen)-8)/76950')
    for card in cards:
        assert d.splitlines().count(card)==1,card
    assert d.count('Rgrade')==4
    assert d.count('DoffGS g s Doff1')==2 and d.count('DoffGD g d Doff2')==2
    assert d.count('RLOAD SPEAKER 0 8.0')==1
    return cards


def model_at(folder,line):
    opts={k:g.model.VERSIONS['C'] for k in (g.KEY,speaker.NAME,'driverZ')}
    with patch.dict(c.OPTIONS,opts),patch.object(c,'NET',g.model.trial_input):
        d=g.guarded(folder,line,g.KEY)
        loud=speaker.fixture(folder,line,speaker.NAME)
    return d,loud


def identify(folder,line):
    ref=E/f'combined-offCguard-{line}.json'
    doc=read(ref)
    d,loud=model_at(folder,line)
    cards=check_base(d)
    for r in doc['runs']:
        assert digest(d,r['input_mVpk'],r['initial_slow_nodes_V'])==r['applied_deck_sha256']
    alt=zero_charge.strip_zero(loud)
    z=doc['runs'][-1]
    seed=z['initial_slow_nodes_V']
    mv=z['input_mVpk']
    result={'resistor':z['applied_deck_sha256'],'loaded':digest(loud,mv,seed),'level':digest(loud,9.,seed),
            'zero':digest(alt,mv,seed),'filter':digest(d.replace('Clpfb sumlp eq2_out 1.5n','Clpfb sumlp eq2_out 1.47n'),mv,seed)}
    assert len(set(result.values()))==len(result)
    return dict(line_V=line,cards=cards,sha256=result,origin=sha(ref),
                attempts=len(doc['runs']),reduced=p.fixture_hash(alt),full=p.fixture_hash(loud))


def main(folder):
    rows=[identify(folder,line) for line in LINES]
    assert all(d['cards']==rows[0]['cards'] for d in rows)
    cards=rows[0]['cards']
    for row in rows:del row['cards']
    sources=[Path(x.__file__) for x in (g,g.off,c,p,g.model,p.parallel,p.parallel.hot.hot,
                                       speaker,zero_charge,g.off.cutoff)]+[Path(__file__)]
    record=dict(release=False,hardware_verified=False,selected_cards=cards,rows=rows,
                scripts={p.name:sha(p) for p in sources},
                scope='Hash the actual initial conditions, pickup drive, external models, guard and load. The speaker and filter entries predict circuit identity. A digest does not imply a completed trial.')
    (E/'output-source.json').write_text(json.dumps(record,allow_nan=False,indent=1)+'\n')
    print(len(rows),sum(r['attempts'] for r in rows),len(cards))


if __name__=='__main__':main(Path(sys.argv[1]))
