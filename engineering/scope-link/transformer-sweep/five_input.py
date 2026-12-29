"""Read the driven winding after shutdown. No device I/O. One result per input step."""
from hashlib import sha256
from pathlib import Path
import csv
import json
import math
import sys

import numpy as np
from PIL import Image

from fit_input import estimate

# 200 mV/div at 10x on the English SDS1062CM screen. Each division spans 25 pixels.
FOOTER = [66,97,81,73,70,0,62,81,73,69,62,0,62,81,73,69,62,0,124,4,124,4,120,0,31,32,64]
LEVELS = (200, 358, 500, 710, 850, 1000, 200)
BASES = {1000:250, 200:1000, 82:2500, 40:5000, 20:10000}


def read_one(root, stem, hz, us):
    with Image.open(root/(stem+'.png')) as pic:
        item = estimate(pic, hz, us, step_v=.2/25, glyph=FOOTER)
        item['digest'] = sha256(pic.convert('RGB').tobytes()).hexdigest()
    samples = np.fromfile(root/(stem+'.bin'), dtype='u1')
    if len(samples)!=15000 or min(samples)==0 or max(samples)==255:
        raise ValueError('Check raw CH1 range')
    # Least squares also works with partial cycles at 82 Hz. Raw units stay in codes.
    t = np.arange(len(samples)) * (12*us*1e-6/len(samples))
    phase = 2*np.pi*hz*t
    basis = np.column_stack((np.ones(len(t)), np.cos(phase), np.sin(phase)))
    coef = np.linalg.lstsq(basis, samples, rcond=None)[0]
    item.update(file=stem+'.png', codes=float(np.linalg.norm(coef[1:])/math.sqrt(2)),
                raw_digest=sha256(samples.tobytes()).hexdigest())
    return item


def step(root, code):
    if not (root/'input.flag').is_file(): raise ValueError('Expected input mode')
    with (root/'schedule.csv').open() as f:
        row = next(r for r in csv.DictReader(f) if r['step']==code)
    hz,us,mv = [int(row[k]) for k in ('hz','us','mv')]
    n = int(code.split('-')[-1])
    if not (1 <= n <= 7 and code==f'{hz}-{n}' and BASES[hz]==us and LEVELS[n-1]==mv):
        raise ValueError('Unknown step')
    one,two = json.loads((root/(code+'.json')).read_text())
    if not (one['channel']==1 and one['outputOn'] and one['waveform']=='SIN' and one['unit']=='VPP'
            and one['frequencyHz']==hz and one['offsetV']==0 and one['loadOhms']=='High Z'
            and abs(1000*one['amplitude']-mv)<.51 and two['channel']==2 and not two['outputOn']):
        raise ValueError('Check generator state')
    frames = [read_one(root,f'{code}-{i}',hz,us) for i in (1,2)]
    distinct = {f['digest']:f for f in frames}
    vpp = float(np.mean([f['vpp'] for f in distinct.values()]))
    codes = float(np.mean([f['codes'] for f in frames]))
    if any(f['flag']!='ok' for f in frames) or not .4*mv < 1000*vpp < .97*mv:
        raise ValueError('Check CH1 contact, time base or input voltage')
    if abs(frames[0]['vpp']-frames[1]['vpp']) > max(.009,.05*vpp):
        raise ValueError('Check CH1 spread')
    if not 31 < codes/vpp < 58 or abs(frames[0]['codes']-frames[1]['codes'])>.12*codes:
        raise ValueError('Check digitizer response')
    if n>1:
        prev = json.loads((root/f'{hz}-{n-1}-fit.json').read_text())
        if any(f['digest'] in distinct for f in prev['frames']):
            raise ValueError('Stale display')
        ratio = (vpp/mv)/(prev['vpp']/prev['mv'])
        if n<7 and not .84 < ratio < 1.35: raise ValueError('Check incremental drive')
    return dict(step=code,hz=hz,us=us,mv=mv,vpp=vpp,vrms=vpp/math.sqrt(8),
                n=len(distinct),codes=codes,frames=frames)


if __name__=='__main__':
    base,code = Path(sys.argv[1]),sys.argv[2]
    point = step(base,code)
    with (base/(code+'-fit.json')).open('x') as out:
        json.dump(point,out,indent=2,allow_nan=False)
    print('%s %d mVpp setting -> %.2f mVpp at 8 ohms, %d views' %
          (code,point['mv'],1000*point['vpp'],point['n']))

