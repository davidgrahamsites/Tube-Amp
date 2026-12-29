"""Run B1 at the conditional 743 pF trial. Keep the ordinary 5.76 kΩ fixed leg."""
from network import ROOT, LEVEL, k, TRIAL, TAP, set_wiper, net
from pathlib import Path
import sys
from unittest.mock import patch
import json

saved = sys.path[:]
try:
    sys.path[:0] = [str(ROOT.parent), str(LEVEL)]
    import fit
    import strong
finally:
    sys.path[:] = saved
assert Path(fit.__file__) == ROOT.parent / 'fit.py' and fit.sw.fixture is k.fixture
BANK = (1198., 743.)


def run(case, mode):
    assert case in TAP and mode in ('switched', 'average')
    def trial(data, name, bank):
        assert name == case and bank == BANK
        wiper = set_wiper(data, case, BANK[1], TRIAL)
        return wiper, net(data, case, BANK[1], TRIAL, wiper, 'held')
    if mode == 'switched':
        with patch.dict(fit.BANKS, {'winding': BANK}), patch.object(fit, 'deck', trial), \
                patch.object(fit.recovered, 'prepare', fit.prepare):
            result = fit.recovered.calculate('winding-'+case, 10, 2 if case=='heavier' else 3)
        assert abs(result['stop_s']-.0009)<1e-12 and result['cycles']==list(range(14,19))
    else:
        trim, circuit = trial(k.board(),case,BANK)
        result = dict(case=case,trim_ohm=trim,**strong.one(circuit,20000,1200,1.35))
        assert result['bridge_rail_room_V'] > 0
    return dict(mode=mode, n=TRIAL, fixed_ohm=k.RG, bank_totals_pF=BANK, result=result,
                release=False,hardware_verified=False)


if __name__ == '__main__':
    assert __debug__ and len(sys.argv)==4 and sys.argv[3] in ('--save','--check')
    case, mode = sys.argv[1:3]
    obj = run(case,mode)
    path = ROOT / 'evidence' / f'{case}-{mode}.json'
    text = json.dumps(obj, indent=1, allow_nan=False)+'\n'
    if sys.argv[3]=='--save':
        path.write_text(text)
    assert path.read_text() == text
    print(case, mode, 'margin',obj['result']['margin_V'],flush=True)
