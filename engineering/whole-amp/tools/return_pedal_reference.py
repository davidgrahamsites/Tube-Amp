"""Authenticate the original CB-400 pedal fixture when supplier files move."""

from hashlib import sha256
from pathlib import Path
import re
from types import SimpleNamespace


def checked_models(reference, sic, diode, tlv):
    names = ('renegade-sic.cb296','renegade-us1g.cb296','renegade-tlv9152.cb387')
    for name, path in zip(names, (sic,diode,tlv), strict=True):
        if sha256(path.read_bytes()).hexdigest() != reference['source_sha256'][name]:
            raise ValueError(f'{path} differs from the CB-400 model for {name}')
    return SimpleNamespace(sic=str(sic),diode=str(diode),model=str(tlv))


def fixture_hash(deck):
    def include_digest(match):
        path = Path(match[1])
        return '.include sha256:'+sha256(path.read_bytes()).hexdigest()
    portable = re.sub(r'(?m)^\.include "([^"\n]+)"$', include_digest, deck)
    return sha256(portable.encode()).hexdigest()
