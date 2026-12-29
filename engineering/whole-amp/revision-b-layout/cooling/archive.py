"""Read the fixed B1 assembly and U6 cases. Do not rerun a circuit or board solver."""
import csv
from dataclasses import dataclass
from hashlib import sha256
import io
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
L = HERE.parent
W = L.parent
R = W / 'revision-b/evidence'
E = L / 'evidence'
U = L / 'u6/evidence'
FILES = {
    'trial': HERE / 'conditions.json',
    'ports': E / 'sink-ports.json',
    'old': E / 'sink-limits.json',
    'envelope': E / 'thermal-envelope-shielded-1.json',
    'device': E / 'regulator-heat.json',
    'fit': E / 'fit.json',
    'chassis': W / 'three-board-layout/chassis.json',
    'u6': U / 'current.json',
    'table': U / 'rows.csv',
    'probes': E / 'carrier-supply.json',
    'limits': R / 'aux-limits.json',
    'sources': R / 'one-parts.csv',
    'groups': R / 'one-china-groups.csv',
}
SCRIPTS = [L / 'heat' / (s + '.py') for s in ('sink_ports', 'assembly', 'sink_limits')]
SCRIPTS += [HERE / (s + '.py') for s in ('archive', 'network', 'margins', 'qualify')]


@dataclass(frozen=True)
class Loads:
    nodes: np.ndarray
    indices: np.ndarray
    taps: np.ndarray
    lines: np.ndarray
    steps: np.ndarray
    direct: np.ndarray

    def mask(self, tap=None, step=None, direct=None):
        mask = np.ones(len(self.nodes), dtype=bool)
        for key, values in ((tap, self.taps), (step, self.steps), (direct, self.direct)):
            if key is not None:
                mask &= (values == key)
        assert mask.any()
        return mask

    def describe(self, i):
        return dict(index=int(self.indices[i]), increment_mA=int(self.steps[i]),
                    tap_V=int(self.taps[i]), line_V=float(self.lines[i]), direct=bool(self.direct[i]))


def source_files():
    if not __debug__:
        raise RuntimeError('Enable assertions for source and network checks.')
    values, hashes = {}, {}
    for name, file in FILES.items():
        raw = file.read_bytes()
        hashes[file] = sha256(raw).hexdigest()
        if file.suffix == '.json':
            values[name] = json.loads(raw)
        else:
            values[name] = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
    for file in SCRIPTS:
        hashes[file] = sha256(file.read_bytes()).hexdigest()
    for key in ('ports', 'envelope', 'old', 'trial', 'u6', 'probes', 'device', 'limits', 'fit'):
        assert not values[key]['release'] and not values[key]['hardware_verified']
    bindings = [
        ('ports', 'inputs', [FILES['fit'], FILES['device'], *SCRIPTS[:2]]),
        ('old', 'inputs', [FILES['ports'], FILES['envelope'], SCRIPTS[0], SCRIPTS[2]]),
        ('u6', 'sha256_from_whole_amp', [FILES[k] for k in ('ports','envelope','probes','limits')]),
    ]
    for key, section, deps in bindings:
        for file in deps:
            assert values[key][section][str(file.relative_to(W))] == hashes[file], (key, file.name)
    assert values['u6']['cases_csv_sha256'] == hashes[FILES['table']]
    assert values['fit']['inputs']['chassis.json'] == hashes[FILES['chassis']]
    assert values['device']['electrical_hash'] == hashes[FILES['limits']]
    assert values['probes']['inputs']['aux-limits.json'] == hashes[FILES['limits']]
    return values, {str(k.relative_to(W)): v for k, v in hashes.items()}


def physical(data):
    fit, frame = data['fit'], data['chassis']
    assert fit['settings']['sink_assignment'] == {'SK624': ['U4'], 'SK426':['U5','U6','U7']}
    assert not fit['clearance_certified']
    boxes = fit['sink_boxes']
    dims = {}
    for ref in ('SK624','SK426'):
        x, y, end, back = boxes[ref]
        width, depth = frame['sink_xywh'][ref][2:]
        np.testing.assert_allclose([end-x, back-y, y], [width, depth, fit['settings']['thermal_faces_y']])
        dims[ref] = [width, frame['sink_height'], depth]
    parts = {row['mpn']: int(row['fit']) for row in data['sources']}
    group, = [r for r in data['groups'] if r['group'] == 'Thermal parts']
    counts = {'LT3086IT7#PBF':2, 'L7805CV':1, 'LM7915CT/NOPB':1}
    assert all(parts[k] == v for k, v in counts.items())
    return dict(width_height_depth_mm=dims, boxes_mm=boxes,
                gap_between_mm=round(boxes['SK624'][0]-boxes['SK426'][2], 3),
                net_vertical_space_mm=frame['outer_xyz'][2]-2*frame['wall']-frame['sink_height'],
                wall_gap_mm=fit['sink_to_wall_mm'], tab_axes_mm={r:t['axis_mm'] for r,t in fit['tabs'].items()},
                face_y_mm=fit['settings']['thermal_faces_y'], regulators=counts,
                thermal_parts=dict(supplier=group['supplier'], quote=group['shanghai_quote'], approved=group['approval']))


def make_loads(data):
    """Recover both sink values with the same power change as the earlier four junctions."""
    ports = data['ports']
    model = ports['models']['shielded']
    assert model['settings'] == data['envelope']['condition']
    assert ports['terminals'] == ['SK624','SK426','U4','U5','U6','U7']
    env = data['envelope']['cases']
    limits = data['limits']['rows']
    assert len(env) == len(limits) == 464
    assert all(r['index'] == q['index'] == i and r['rectifier'] == q['digest']
               for i, (r, q) in enumerate(zip(env, limits)))
    keys = ports['terminals']
    old = np.array([[r['sink_C'][k] for k in keys[:2]] + [r['j_C'][k] for k in keys[2:]] for r in env])
    np.testing.assert_allclose(old[102], model['nodes_C'], atol=1.e-7, rtol=0)
    response = np.array(model['H'])[:,2:]
    paired, steps, indices, fresh, lines = [], [], [], [], []
    max_diff = 0.
    direct = {(r['index'], r['increment_mA']):r for r in data['probes']['rows']}
    receipt = {(r['index'], r['increment_mA']):r for r in data['u6']['direct']['rows']}
    assert len(direct) == len(receipt) == 32 and direct.keys() == receipt.keys()
    for step in data['trial']['increments_mA']:
        rows = [r for r in data['table'] if float(r['extra_A']) == step/1000]
        assert [int(row['index']) for row in rows] == list(range(464))
        for i, row in enumerate(rows):
            q = limits[i]
            assert float(row['line_V']) == q['line_V'] and row['mode'] == q['mode']
            delta = np.array([0.,0.,float(row['U6_W'])-q['upper_W']['U6'],float(row['U7_W'])-q['upper_W']['U7']])
            if not step:
                assert max(abs(delta)) < 1.e-9
                delta[:] = 0.
            v = old[i] + response@delta
            max_diff = max(max_diff, abs(v[4]-float(row['shielded_U6_C'])),
                           abs(max(v[2:])-float(row['shielded_peak_C'])))
            paired.append(v)
            steps.append(step)
            indices.append(i)
            fresh.append(False)
            lines.append(q['line_V'])
            if (i,step) in direct:
                d, r = direct[i,step], receipt[i,step]
                assert d['reference_digest'] == q['digest'] and d['valid_input']
                assert d['tap'] == (120 if q['line_V'] < 150 else 220)
                changes = np.array([d['upper_W'][k] - q['upper_W'][k] for k in keys[2:]])
                vd = old[i] + response@changes
                max_diff = max(max_diff, max(abs(vd[j]-r['junction_only_C']['shielded'][k])
                                               for j, k in enumerate(keys[2:], 2)))
                paired.append(vd)
                steps.append(step)
                indices.append(i)
                fresh.append(True)
                lines.append(q['line_V'])
    assert max_diff < 1.e-7 and len(paired) == 4*(464+8)
    loads = Loads(np.array(paired),np.array(indices),np.where(np.array(lines)<150,120,220),
                  np.array(lines),np.array(steps),np.array(fresh))
    return loads, max_diff
