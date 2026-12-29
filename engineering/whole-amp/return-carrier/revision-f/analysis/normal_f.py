"""Repeat every F calibration with two start estimates. Check J7 and both direct current returns."""
from pathlib import Path
import sys,json
from unittest.mock import patch
import pilot_f as f
from pilot_f import sha,read
import normal_bias as bias
HERE=Path(__file__).resolve().parent
TARGET=HERE/'evidence/normal-bias.json'
CASES=[('half-all','heavier',1),('half-all','lighter',2),('catalog-drawn','masked',1),('catalog-drawn','bare',2)]


def compare(work):
    observed=bias.NODES+('top_r1','ac_p','signal','ac_n','ref_n')
    with patch.object(bias.e,'use_e',f.use_f),patch.object(bias,'NODES',observed):
        records=[bias.record(work,*row)for row in CASES]
    for item in records:
        for variant in item['results'].values():
            for run in [variant['standard'],variant['alternate']]:
                dc=run['dc_V']
                assert abs(dc['top_r1']-15)<.001
                assert all(abs(dc[x])<1.e-4 for x in observed[-4:])
                assert abs((15-dc['top_r1'])/f.CONTACT-(dc['top_r1']-dc['eqref'])/22000)<1.e-8
    return dict(board='T05-F',checks=records,initial_guess=bias.HINTS,alternate_guess=bias.ALT,rates_Hz=bias.RATES,
        code={p.name:sha(p)for p in [Path(__file__),Path(bias.__file__),Path(f.__file__),f.BOARD,f.SEAL,f.WINDOW]},
        closed_ohm=f.CONTACT,ac_only_at_U2=True,operating_point_only=True,transition_covered=False,
        hardware_verified=False,release=False,operation_authorized=False)


if __name__=='__main__':
    assert __debug__
    doc=compare(Path(sys.argv[1]))
    out=json.dumps(doc,separators=(',',':'),allow_nan=False)+'\n'
    if '--check'not in sys.argv:TARGET.write_text(out)
    assert TARGET.read_text()==out
    print('normal_f.py',len(doc['checks'])*2,'DC and AC pairs')
