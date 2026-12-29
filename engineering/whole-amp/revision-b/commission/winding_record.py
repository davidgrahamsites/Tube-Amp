"""Read one exported ADC record and its metrology information. Print a comparison only."""
from pathlib import Path
from hashlib import sha256
from math import isfinite
import sys
import json
import csv
import io
import re
import numpy as np
import winding

HEAD=['sample','shunt_code','phase_V']
META=('source','calibration','phase_basis','state_basis','clock_synchronized','capture_intact',
      'adc','input_gain','oversampling_ratio','sample_Hz','shunt_ohm','line_Hz','full_scale_V',
      'gain_fraction','offset_V','phase_error_V','phase_limit_V','skew_us','initial_A')


def distinct(pairs):
    z={}
    for k,v in pairs:
        if k in z:raise ValueError('Repeated metadata field')
        z[k]=v
    return z


def number(x):
    if type(x) not in (float,int) or not isfinite(x):raise ValueError('Supply a finite number')
    return float(x)


def require(c):
    if type(c)!=dict or set(c)!=set(META):raise ValueError('Review missing and extra calibration fields')
    for key in ('source','calibration','phase_basis','state_basis'):
        if type(c[key])!=str or c[key].strip().lower() in ('','unknown','n/a','none','pending','?'):
            raise ValueError('Identify the record for '+key)
    if c['clock_synchronized'] is not True or c['capture_intact'] is not True:
        raise ValueError('Reject an unverified acquisition or clock')
    fixed={'input_gain':4,'oversampling_ratio':128,'sample_Hz':32000,'shunt_ohm':.1,'full_scale_V':.3}
    if c['adc']!='ADS131M04' or any(number(c[k])!=v for k,v in fixed.items()):
        raise ValueError('Use the studied winding detector configuration')
    if (number(c['line_Hz']) not in (50,60) or not 0<number(c['gain_fraction'])<=winding.GAIN
        or not 0<number(c['offset_V'])<=winding.OFFSET or not 0<=number(c['skew_us'])<=250.
        or not 0<number(c['phase_error_V'])<number(c['phase_limit_V'])):
        raise ValueError('Calibration limits missing or outside the study')
    state=c['initial_A']
    if type(state)!=list or len(state)!=2 or any(type(v)!=list or len(v)!=2 for v in state):
        raise ValueError('Give two independent thermal filter state intervals')
    for a,b in state:
        if not 0<=number(a)<=number(b)<=5:raise ValueError('Invalid thermal filter interval')


def channels(rows,c):
    require(c)
    reader=csv.reader(rows,strict=True)
    if next(reader,None)!=HEAD:raise ValueError('Check the sample, current and phase headings')
    codes=[]
    phase=[]
    for i,row in enumerate(reader):
        if len(row)!=3 or row[0]!=str(i):raise ValueError('Missing, repeated or unsynchronized index')
        if re.fullmatch(r'[+-]?[0-9]+',row[1]) is None:raise ValueError('Require a signed decimal code')
        n=int(row[1])
        if n<=-8388608 or n>=8388607:raise ValueError('Clipped winding channel')
        v=float(row[2])
        if not isfinite(v) or abs(v)+c['phase_error_V']>=c['phase_limit_V']:
            raise ValueError('Uncertain phase input range')
        codes.append(n)
        phase.append(v)
    return np.asarray(codes,dtype=np.int64),np.asarray(phase),c['line_Hz'],c['phase_error_V'],c['initial_A']


def report(channel_data,c):
    a=winding.evaluate(*channel_data)
    a.update(source=c['source'],scope='Saved post-filter samples only. Bounds include the full study error allowance. A physical overload, firmware vote, relay operation and anti-alias performance require separate records.')
    return a


def parse(rows,c):
    return report(channels(rows,c),c)


def load(data,meta):
    raw=meta.read_bytes()
    c=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=distinct)
    samples=data.read_bytes()
    rows=io.StringIO(samples.decode('utf-8-sig'),newline='')
    hashes=dict(csv_sha256=sha256(samples).hexdigest(),metadata_sha256=sha256(raw).hexdigest())
    return channels(rows,c),c,hashes


def read(data,meta):
    values,c,hashes=load(data,meta)
    a=report(values,c)
    a.update(hashes)
    return a


if __name__=='__main__':
    if len(sys.argv)!=3:raise SystemExit('Supply the saved sample CSV and the metadata JSON.')
    print(json.dumps(read(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,allow_nan=False))
