"""Export the actual CB-120 modeled LED pulse shapes for the isolated contact fixture."""
import argparse
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re
import struct
import subprocess
from tempfile import TemporaryDirectory

from driver_reservoir_discharge import MODULE, port_detector, trial
from regulator_bank import EXE

ONSET = .002
END = .0062
MAX_ERROR_A = .5e-6


def trace_runner(deck, tests):
    # LTspice stores a double time and a single current per saved point.
    with TemporaryDirectory() as directory:
        path=Path(directory)/'led.cir'
        path.write_text(deck.split('.meas tran ',1)[0]+'.save I(Vledmain)\n.end\n')
        subprocess.run([EXE,'-b',str(path)],check=True,capture_output=True,timeout=90)
        data=path.with_suffix('.raw').read_bytes()
    header,binary=data.split('Binary:\n'.encode('utf-16le'),1)
    info=header.decode('utf-16le')
    names=re.findall(r'^\s*\d+\s+(\S+)\s+\S+\s*$',info.split('Variables:',1)[1],re.M)
    if [s.lower() for s in names]!=['time','i(vledmain)']:
        raise ValueError('Unexpected waveform columns')
    rows=[(abs(t),i) for t,i in struct.iter_unpack('<df',binary)]
    if len(rows)!=int(re.search(r'No. Points:\s*(\d+)',info)[1]):
        raise ValueError('Incomplete binary record')
    if not all(isfinite(t) and isfinite(i) for t,i in rows) or rows[-1][0]<END:
        raise ValueError('Nonfinite or truncated waveform')
    if any(b[0]<=a[0] for a,b in zip(rows,rows[1:])):
        raise ValueError('Non-increasing waveform time')
    return dict(waveform=rows)


def at_time(rows, times, t):
    index=bisect_left(times,t)
    if times[index]==t:
        return rows[index]
    t0,i0=rows[index-1]
    t1,i1=rows[index]
    return (t,i0+(t-t0)*(i1-i0)/(t1-t0))


def simplify(rows):
    """Bound vertical interpolation error on each piecewise-linear segment."""
    keep={0,len(rows)-1}
    pairs=[(0,len(rows)-1)]
    while pairs:
        left,right=pairs.pop()
        t0,i0=rows[left]
        t1,i1=rows[right]
        worst=MAX_ERROR_A
        split=None
        for index in range(left+1,right):
            t,i=rows[index]
            error=abs(i-i0-(t-t0)*(i1-i0)/(t1-t0))
            if error>worst:
                split,worst=index,error
        if split is not None:
            keep.add(split)
            pairs.extend(((left,split),(split,right)))
    return [rows[i] for i in sorted(keep)]


def area(rows):
    return sum((b[0]-a[0])*(a[1]+b[1])/2 for a,b in zip(rows,rows[1:]))


def export_case(job):
    model,reference,feed_ohm=job
    delay_ms=float(reference['event'].split()[-1])
    start=ONSET+delay_ms/1000
    spec=(model,reference['raw_V'],reference['temperature_C'],'passive',reference['event'],None)
    rows=trial(spec,trace_runner,feed_ohm=feed_ohm)['waveform']
    times=[t for t,i in rows]
    pulse=[at_time(rows,times,start)]+[r for r in rows if start<r[0]<END]+[at_time(rows,times,END)]
    compact=simplify(pulse)
    prestart=ONSET-25e-6
    lead=[at_time(rows,times,prestart)]+[r for r in rows if prestart<r[0]<start]+[pulse[0]]
    points=simplify(lead)[:-1]+compact
    peak=max(i for _,i in compact)
    charge=area(compact)
    if abs(peak-reference['short_peak'])>1e-6 or abs(charge-reference['short_charge'])>2.1e-9:
        raise ValueError(f"Pulse differs from retained measurements at {spec[1:]}")
    return dict(raw_V=spec[1],temperature_C=spec[2],delay_ms=delay_ms,
                reference_peak_A=reference['short_peak'],reference_charge_C=reference['short_charge'],
                exported_peak_A=peak,exported_charge_C=charge,points=len(points)),points


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library',type=Path)
    parser.add_argument('--feed',type=int,choices=(330,390),default=390)
    args=parser.parse_args()
    stem='relay-pulse-reference' if args.feed==390 else 'relay-pulse-reference-330'
    dest=MODULE/'results'
    source=dest/('driver-reservoir-discharge.json' if args.feed==390 else 'dual-relay-load.json')
    refs=[r for r in json.loads(source.read_text())['rows'] if r['discharge']=='passive'
          and r['fault'] is None and r['event'].startswith('short at ')]
    assert len(refs)==16
    with TemporaryDirectory() as directory:
        model=port_detector(args.library,Path(directory))
        with ThreadPoolExecutor(max_workers=3) as pool:
            records=list(pool.map(export_case,[(model,r,args.feed) for r in refs]))
    csv_path=dest/(stem+'.csv')
    with csv_path.open('w',newline='') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow(('raw_V','temperature_C','short_delay_ms','time_from_rail_loss_s','simulated_LED_A'))
        for meta,pts in records:
            for t,i in pts:
                writer.writerow((meta['raw_V'],meta['temperature_C'],meta['delay_ms'],f'{t-ONSET:.12g}',f'{i:.12g}'))
    receipt=dict(origin='LTspice simulation',source_sha256=sha256(source.read_bytes()).hexdigest(),
                 csv_sha256=sha256(csv_path.read_bytes()).hexdigest(),
                 max_interpolation_error_A=MAX_ERROR_A,rows=[m for m,_ in records])
    (dest/(stem+'.json')).write_text(json.dumps(receipt,indent=1)+'\n')


if __name__=='__main__':
    main()
