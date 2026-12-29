"""Check the 372JX drawing against the upper tray and prior heater replay."""
from hashlib import sha256
import json
from pathlib import Path

AMP = Path(__file__).resolve().parents[2]


def run():
    chassis = json.loads((AMP / 'three-board-layout/chassis.json').read_text())
    winding_file = AMP / 'simulation/winding-comparison.json'
    winding = [row for row in json.loads(winding_file.read_text())['rows'] if row['part'] == '372JX']
    dimensions = {'A': (3.750, .063), 'B': (4.436, .125), 'C': (4.560, .063),
                  'D': (3.000, .063), 'E': (3.313, .063)}
    mm = {name: dict(min_mm=(nom - tol) * 25.4, nominal_mm=nom * 25.4, max_mm=(nom + tol) * 25.4)
          for name, (nom, tol) in dimensions.items()}
    inside = chassis['outer_xyz'][2] - 2 * chassis['wall']
    heater = []
    for fraction in (.9, 1., 1.1):
        group = [x['heater_Vrms'] for x in winding if x['line_fraction'] == fraction]
        if len(group) != 18:
            raise ValueError('Expected two mains configurations, three load levels and three copper cases')
        heater.append(dict(line_fraction=fraction, cases=len(group),
                           minimum_winding_Vrms=min(group), maximum_winding_Vrms=max(group)))
    return dict(checkpoint='CB-211', drawing='https://www.hammfg.com/files/parts/pdf/372JX.pdf',
                dimensions=mm, upright_tray_inside_mm=inside,
                upright_min_height_excess_mm=mm['C']['min_mm'] - inside,
                smallest_body_axis_min_mm=min(mm[k]['min_mm'] for k in 'ABC'),
                warm_heater_nominal_A=4.3815, rated_heater_A=8,
                warm_heater_drawing_fraction=4.3815 / 8, heater=heater,
                winding_rows_sha256=sha256(winding_file.read_bytes()).hexdigest(),
                heater_socket_verified=False, module_mount_verified=False)


if __name__ == '__main__':
    target = AMP / 'mechanical/review/372jx-enclosure-heater.json'
    target.write_text(json.dumps(run(), indent=2) + '\n')
