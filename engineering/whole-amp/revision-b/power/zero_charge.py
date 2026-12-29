"""Remove a zero-charge capacitor from the two guarded speaker subcircuits. Keep the drive unchanged."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import re
import sys

import loaded_guard as driver
from speaker_cases import choose

BLOCK=re.compile(r'(?ms)^\.subckt Cgd_650V[^\n]+\n.+?^\.ends Cgd_650V[^\n]*')
DIGEST='c2c88c8e0f47e1bdf69a435bea2e4911ad02bb8e0b8f76c26825c6d0052ac57d'
BASE=driver.fixture


def strip_zero(s):
    # The second fitted charge term has a zero coefficient for every finite input.
    # E2 consequently holds m2 at g. Keep E2, rshunt and cshunt. Do not touch Qgs2.
    def edit(m):
        card=m.group(0)
        assert sha256(card.replace('Cgd_650V_B','Cgd_650V').encode()).hexdigest()==DIGEST
        assert card.count('.param a2={0*(acgd)}')==1 and 'E2 d m2 value={v(d,g)-Qgd2(' in card
        assert card.count('C02 m2 g {c0}\n')==1 and 'C01 m1 g {c0}' in card
        return card.replace('C02 m2 g {c0}\n','')
    d,n=BLOCK.subn(edit,s)
    assert n==2 and d.count('C02 m2 g {c0}')==2
    assert d.count('Qgs2(')==s.count('Qgs2(') and d.count('Qgd1(')==s.count('Qgd1(')
    assert BLOCK.sub('',s)==BLOCK.sub('',d)
    return d


def run(folder,line):
    path=driver.E
    origin=path/f'combined-{driver.g.KEY}-{line}.json'
    original=json.loads(origin.read_text())
    fixture={}
    def substitute(*args):
        s=BASE(*args)
        d=strip_zero(s)
        if not fixture:
            for wrong in (s.replace('a2={0*(acgd)}','a2={1n*(acgd)}',1),s.replace('Qgd2(','Qgd1(',1)):
                try:strip_zero(wrong)
                except AssertionError:continue
                raise AssertionError('incompatible shape was accepted')
            fixture.update(full=driver.p.fixture_hash(s),reduced=driver.p.fixture_hash(d),block=DIGEST)
            assert fixture['full']!=fixture['reduced']
            print('zero_charge.py',line,fixture,flush=True)
        return d
    # Keep the original receipt and the alternate result in separate files.
    with TemporaryDirectory(dir=folder) as td:
        work=Path(td)
        (work/origin.name).symlink_to(origin.resolve())
        with patch.object(driver,'NAME','driverZ'),patch.object(driver,'fixture',substitute),patch.object(driver,'E',work):
            driver.run(folder,line,[128,256])
        z=json.loads((work/f'loaded-guard-{line}.json').read_text())
    assert original['runs'][-1]['initial_slow_nodes_V']==z['seed']
    assert original['drive_mVpk']==z['drive_mVpk']
    assert all(q['duration_s']==.9 and q['steady']['cutoff']['last']>=.9-1.e-9 for q in z['trials'])
    z['hashes'][Path(__file__).name]=sha256(Path(__file__).read_bytes()).hexdigest()
    z.update(zero_charge=fixture,variant='Keep both gate junctions and the first fitted gate-drain charge term. Remove two C02 terms whose specified voltage is identically zero. Compare with a matched complete deck at another line point.')
    (path/f'zero-guard-{line}.json').write_text(json.dumps(z,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]),choose(sys.argv[2]))
