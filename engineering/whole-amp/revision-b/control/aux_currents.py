"""Recover every input load at the last deck boundary. No SPICE solver or cache reuse."""
from hashlib import sha256
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import redirect_stdout
import io
import json
import math

import jack_budget as j
import bridge_charger_load as bank
import guard_transformer as guard
import check_return_transformer_load as winding
import check_return_protection_feed as control
import screen_envelope as sc
import u4_margin as heat
import logic_heatsink as cooling
import raw_monitor_load
import veto_supply_load
import cascade_heat
import schottky_bridge

E=j.E
DEL=j.feed.reservoir_delivery
TRIAL=j.trial.a
SOURCE=E/'jack-budget.json'
INPUTS=[Path(q.__file__) for q in (j,j.budget,j.trial,j.feeds,TRIAL,TRIAL.bridge,DEL,j.feed,control,
       winding,guard,bank,heat,cooling,raw_monitor_load,veto_supply_load,cascade_heat,schottky_bridge,sc)]
INPUTS.extend([Path(__file__),SOURCE,j.trial.SRC,E/'bank-screen.json',
    heat.MODULE/'envelope-contract.json',heat.MODULE/'results/guard-transformer.json'])


class Recorded(Exception):
    pass


def close(x,y):
    assert math.isclose(x,y,rel_tol=1.e-9,abs_tol=1.e-10),(x,y)


def capture(folder,row):
    index=row['index']
    profile={}
    raw={}
    currents=sc.currents
    convert=DEL.bank_deck

    def record(contract,load):
        out,pos,neg=currents(contract,load)
        profile.update(load=load.copy(),base_A=out.copy(),iq_with_leak_A=contract['iq_A'].copy(),low_V=contract['thermal_output_bound_V'])
        return out,pos,neg

    def final(*args):
        deck,current=convert(*args)
        assert sha256(deck.encode()).hexdigest()==row['digest'],index
        raw.update(current)
        raise Recorded

    def stop(*args):
        raise AssertionError("The current check must stop before simulation.")

    with patch.object(sc.spice,'load',stop),patch.object(sc,'currents',record),patch.object(DEL,'bank_deck',final):
        try:
            j.fixed(folder,index)
        except Recorded:
            pass
        else:
            raise AssertionError('Missing raw load')
    base=profile['base_A']
    heavy=profile['load']['name']=='expansion_stress'
    ref=(TRIAL.EMPTY if row['empty'] else TRIAL.REF)[row['case']]
    extra=ref['audio_A']
    assert profile['low_V']==dict(U4=11.4,U5=4.75,U6=14.5,U7=14.25)
    assert profile['load']['name']==row['delivered_load']['name']
    close(base['U7'],row['delivered_load']['audio_each_rail_A']+(.015 if heavy else 0))
    close(base['U6'],base['U7'])
    close(profile['iq_with_leak_A']['U6'],(.0105+heat.PRELOAD if heavy else .00125))
    close(profile['iq_with_leak_A']['U5'],.0095)
    q=dict(U4=.025 if heavy else .001,U5=.0095,U6=.0105 if heavy else .00025,U7=.006 if heavy else .001)
    preload=heat.PRELOAD if heavy else .001
    loads=dict(U4=row['max_feed_A']-q['U4'],U5=base['U5'],U6=base['U6']+preload+extra,U7=base['U7'])
    close(row['max_feed_A'],base['U4'] if heavy else base['U4']+.001)
    for value in row['U5_reconstruction']['current_A']:
        close(value,loads['U5']+q['U5'])
    other=dict(positive=raw['IP']-sum(loads[x]+q[x] for x in ('U4','U6')),
               negative=raw['IN']-loads['U7']-q['U7'])
    assert min(other.values())>=0 and other['positive']>row['raw_A']
    return dict(index=index,digest=row['digest'],mode=profile['load']['name'],out_A=loads,
                ground_A=q,preload_U6_A=preload,extra_U6_A=extra,raw_A=raw,other_raw_A=other)


def run():
    source=json.loads(SOURCE.read_text())
    hashes={p.name:j.sha(p) for p in INPUTS}
    assert all(hashes.get(name)==h for name,h in source['hashes'].items())
    assert hashes['jack-budget.json']==j.sha(SOURCE)
    manifest=TRIAL.trial_manifest()
    with TemporaryDirectory() as tmp,patch.object(TRIAL,'trial_manifest',lambda:manifest),redirect_stdout(io.StringIO()):
        rows=[capture(Path(tmp),r) for r in source['rows']]
    assert len(rows)==464
    by_mode={}
    for r in rows:
        shared={k:r[k] for k in ('out_A','ground_A','preload_U6_A','extra_U6_A')}
        assert by_mode.setdefault(r['mode'],shared)==shared
    out=dict(hardware_verified=False,release=False,hashes=hashes,profiles=by_mode,rows=rows,
             note='Rebuild the 464 final bank decks through the last wiring and load step. Stop before simulation. Separate leakage and raw current from regulator ground and load current. Apply the audio allowance once on U6.')
    (E/'aux-currents.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    print(len(rows),len(set(r['digest'] for r in rows)),by_mode)


if __name__=='__main__':run()
