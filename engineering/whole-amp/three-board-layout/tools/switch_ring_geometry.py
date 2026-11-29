"""Integrate bridge-track coupling over saved three-dimensional switch-return paths."""
from pathlib import Path
import argparse
import json
import numpy as np


def estimate(bridge, loop, panels):
    # Coordinates in mm. The Neumann mutual inductance coefficient is 0.1 nH/mm.
    t = (np.arange(panels) + .5) / panels
    poly = np.asarray(loop + [loop[0]], dtype=float)
    delta = np.diff(poly, axis=0)
    midpoints = poly[:-1,None,:] + delta[:,None,:] * t[None,:,None]
    result = 0.0
    for track in bridge:
        start, end = np.array(track['start_mm']), np.array(track['end_mm'])
        direction = end - start
        points = start + t[:,None] * direction
        separation = midpoints[:,:,None,:] - points[None,None,:,:]
        distance = np.sqrt((separation**2).sum(axis=-1) + .2**2)
        signed = .1 * np.dot(delta @ direction, (1 / distance).mean(axis=(1,2)))
        result += abs(signed)
    return result


def refine(receipt, panels=(5, 20, 40, 80)):
    return {name:{ch:{str(n):estimate(receipt['bridge_tracks'], data['loop_xyz_mm'], n)
                      for n in panels} for ch,data in channels.items()}
            for name,channels in receipt['boards'].items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('geometry', type=Path)
    args = parser.parse_args()
    print(json.dumps(refine(json.loads(args.geometry.read_text())), indent=2))
