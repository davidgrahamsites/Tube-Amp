"""Select matched 6.5 µH timing and gain parts while preserving the measured trial references."""
from pathlib import Path
import sys
import json
from copy import deepcopy

HERE = Path(__file__).resolve().parent
REV = HERE.parent
sys.path.insert(0,str(REV/'return-match'))
import tone_hold as hold
from tone_hold import v, rm, E, read, sha, trial
import leg_fit

TARGET = read(trial.FULL)
BASE = [q['request'] for q in TARGET['cases']]
assert len(BASE)==54 and TARGET['generator']==v.inputs()
assert not TARGET['release'] and not TARGET['hardware_verified']
assert list(leg_fit.cases('fine'))==BASE[:18]
assert all(q['allowance']['divider']==.0015 and q['allowance']['track']==.006 for q in BASE)


def setting(member, cg=784., divider=.0006, track=.006, switch=None):
    original = BASE[member-1]
    q = deepcopy(original)
    q['allowance'].update(divider=divider,track=track)
    if q['pf']==1000 and q['low']==.7:
        assert q['Cg_pF']==784.5
        q['Cg_pF'] = cg
    if switch is not None:
        assert q['side']==0 and switch>=.135
        q['switch_ohm'] = switch
    return q


def deck(folder, member, q):
    base = TARGET['cases'][member-1]
    assert base['request']['hz']==q['hz'] and base['case']==v.identity(q)
    cold, active, transient, fit = v.build(folder,q)
    assert abs(fit['initial_Vrms']-rm.TARGET)<.00005
    assert fit['winding']==base['fit']['winding']
    assert fit['bridge_dB']==base['fit']['bridge_dB']
    assert rm.trial.signal_source('pedal',q['hz'],1.35) in transient
    assert all(k in transient for k in ('VLV pos15 0 15','Veqsense eqv pos15 0','Ceqchip eq2_out signal'))
    assert rm.fixture_hash(transient)==fit['transient']
    return cold,active,transient,fit
