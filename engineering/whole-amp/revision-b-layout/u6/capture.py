"""Read the preserved electrical and thermal records. Reject broken source links."""
from hashlib import sha256
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REV = ROOT / 'revision-b'
LAYOUT = HERE.parent
AUX = ROOT / 'aux-supply/tools'
FILES = {
    'bank': REV / 'evidence/bank-screen.json',
    'pickup': REV / 'evidence/pickup-budget-120.json',
    'jack': REV / 'evidence/jack-budget.json',
    'loads': REV / 'evidence/aux-currents.json',
    'limits': REV / 'evidence/aux-limits.json',
    'direct': LAYOUT / 'evidence/carrier-supply.json',
    'rectifier': LAYOUT / 'evidence/loss-rectifier.json',
    'carrier': REV / 'evidence/carrier-load.json',
    'enable': LAYOUT / 'evidence/power-enable.json',
    'budget': REV / 'evidence/bridge-budget.json',
    'driver': ROOT / 'simulation/return-mode-current.json',
    'ports': LAYOUT / 'evidence/sink-ports.json',
    'copper': LAYOUT / 'evidence/power-ports.json',
    'thermal': LAYOUT / 'evidence/thermal-responses.json',
    'detail': LAYOUT / 'evidence/thermal-target-1-102.json',
    'target': LAYOUT / 'evidence/thermal-envelope-target-1.json',
    'shielded': LAYOUT / 'evidence/thermal-envelope-shielded-1.json',
    'trials': HERE / 'trials.json',
}
FACTORIES = [
    REV / 'evidence/supply-10mA.json', REV / 'signal/bridge_budget.py', REV / 'signal/carrier_record.py',
    *[REV / 'signal' / (name + '.py') for name in (
        'carrier_jobs', 'carrier_meter', 'bin_snapshot', 'bridge_draw', 'return_model', 'winding_bins')],
    *[REV / 'control' / (name + '.py') for name in (
        'aux_currents', 'aux_limits', 'jack_budget', 'pickup_budget', 'auxiliary', 'bank_options', 'feeds')],
    *[AUX / (name + '.py') for name in (
        'reservoir_delivery', 'check_return_protection_feed', 'check_return_transformer_load')],
    *[LAYOUT / 'heat' / (name + '.py') for name in (
        'power_loss', 'assign', 'contacts', 'sink_ports', 'envelope', 'transfer', 'evaluate', 'carrier_limits', 'carrier_supply', 'rectifiers', 'assembly', 'influence')],
    *[HERE / name for name in ('capture.py', 'study.py', 'cases.py', 'direct.py', 'assess.py')],
]


def load():
    if not __debug__:
        raise RuntimeError('Enable Python assertions to run the source checks.')
    values, fingerprints = {}, {}
    for name, file in FILES.items():
        raw = file.read_bytes()
        fingerprints[file] = sha256(raw).hexdigest()
        values[name] = json.loads(raw)
    for file in FACTORIES:
        fingerprints[file] = sha256(file.read_bytes()).hexdigest()

    # Check the direct links. The heat records store names from the whole-amp root.
    linked = set()
    for name in ('limits', 'loads', 'budget', 'carrier', 'direct', 'pickup', 'jack', 'target', 'shielded', 'ports', 'thermal'):
        record = values[name]
        references = record.get('hashes', record.get('inputs'))
        assert references and not record.get('release') and not record['hardware_verified']
        if name == 'carrier':
            references = {**references, **record['meter']}
        for path, actual in fingerprints.items():
            key = str(path.relative_to(ROOT)) if name in ('target', 'shielded', 'ports') else path.name
            if key in references:
                assert actual == references[key], (name, key, 'stale input')
                linked.add(path)
    assert values['bank']['source'] == fingerprints[REV / 'evidence/supply-10mA.json']
    for name in ('bank', 'pickup', 'jack', 'loads', 'limits', 'driver', 'copper', 'enable', 'rectifier', 'thermal', 'detail'):
        assert FILES[name] in linked, (name, 'missing input hash')
    assert all(path in linked for path in FACTORIES if path.parent != HERE)
    return values, {str(path.relative_to(ROOT)): digest for path, digest in fingerprints.items()}
