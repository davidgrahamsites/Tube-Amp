"""Assemble an independently transcribed diode card and compare the complete CB-495 deck."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import json
import re
import sys

from native_checks import WHOLE
sys.path.insert(0,str(WHOLE/'tools'))
import check_mable_filter_trial as trial
import low_cap_charger
import vendor_bridge
from return_pedal_reference import fixture_hash

# Independent parameter input from the Diodes US1G model. Keep the legacy raw-file
# check in vendor_bridge intact. This adapter has its own input and deck checks.
DIODE=dict(IS='540p',RS='0.116',BV='400',IBV='5.00u',CJO='37.0p',M='0.333',N='1.70',TT='72.0n')


@contextmanager
def fixture_pair(_unused,terminal,charger,*args,**kw):
    original=vendor_bridge.gain._load
    card='D ( '+' '.join(k+'='+v for k,v in DIODE.items())+' )'
    def insert(deck):
        deck,n=re.subn(r'(?mi)^(\.model bridge18[ab](?:B20)?) D\(.*?\)$',r'\1 '+card,deck)
        if n!=4:
            raise ValueError('Check the four rectifier aliases')
        original(deck)
    with patch.object(vendor_bridge.gain,'_load',insert),vendor_bridge.dual_bridge(
            *args,terminal_pF=terminal,charger_pF=charger,**kw):
        yield


def calibration_base(sic,tlv):
    spec=json.loads((trial.SIM/'return-equalizer-trim.json').read_text())['source_sha256']
    basis=json.loads((trial.SIM/'mable-filter-trial.json').read_text())
    verified={}
    for name,path in [('renegade-sic.cb296',sic),('renegade-tlv9152.cb387',tlv)]:
        digest=sha256(path.read_bytes()).hexdigest()
        if digest!=spec[name]:
            raise ValueError(name+' model does not match the reference')
        verified[name]=digest
    files=SimpleNamespace(sic=str(sic.resolve()),diode=None,model=str(tlv.resolve()))
    with patch.object(low_cap_charger,'vendor_pair',fixture_pair):
        base=trial.trial_decks(files,basis['winding'])['one_stage']
    row=basis['rows']['one_stage']
    deck=trial.set_gain(base,4990+row['trimmer_ohm'],20)
    actual=fixture_hash(deck)
    if actual!=row['deck_sha256']:
        raise ValueError(('Reference deck mismatch',actual,row['deck_sha256']))
    return base,dict(verified_files=verified,rectifier_source=vendor_bridge.DIODE_SOURCE,
             parameters=DIODE,method='US1G numeric parameters transcribed independently. The original US1G text file was unavailable. Checked the complete nominal circuit with portable include digests against CB-495.',
             nominal_deck_sha256=actual,nominal_deck_matches=True)
