"""Compare the fitted amplifier model with plate and screen currents in JJ's EL34 drawing."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

SIM=Path(__file__).resolve().parents[1]/'simulation'
PDF_HASH='7d53540728142c4c56146cdb9bf6c5d282602147319fe882c335fb03b7ccc00a'
SOURCE='https://www.jj-electronic.com/images/stories/product/power_tubes/pdf/el34_e34l.pdf'


def trace_current(curve, x):
    for op,*points in curve['items']:
        if points[0].x<=x<=points[-1].x:
            break
    else:
        raise ValueError('Test point is outside the traced curve')
    if op=='l':
        fraction=(x-points[0].x)/(points[1].x-points[0].x)
        return points[0].y+fraction*(points[1].y-points[0].y)
    if op!='c' or not all(a.x<=b.x for a,b in zip(points,points[1:])):
        raise ValueError('Expected a monotonic cubic')
    def bezier(t, coord):
        v=[getattr(p,coord) for p in points]
        return (1-t)**3*v[0]+3*t*(1-t)**2*v[1]+3*t*t*(1-t)*v[2]+t**3*v[3]
    lo,hi=0.,1.
    for _ in range(45):
        mid=(lo+hi)/2
        if bezier(mid,'x') < x:
            lo=mid
        else:
            hi=mid
    return bezier((lo+hi)/2,'y')


def chart_points(path):
    import pymupdf
    if hashlib.sha256(path.read_bytes()).hexdigest()!=PDF_HASH:
        raise ValueError('JJ drawing changed; recheck the grid and the numbered curves')
    with pymupdf.open(path) as document:
        paths=document[1].get_drawings()
    # Page 2 left plot. Path 179 is the -60 V gridline; 182 is 0 V.
    left,right=paths[179]['rect'],paths[182]['rect']
    bottom,top=left.y1,paths[166]['rect'].y0   # 0 and 300 mA
    rows=[]
    # Curve number, plate volts, screen volts, solid/dashed draw indexes, test grid volts.
    for n,plate,screen,ia,ig,grids in [
        (1,250,250,194,197,[-20,-16,-12,-8]),
        (2,350,375,193,196,[-36,-32,-28,-24,-20]),
        (3,400,425,192,195,[-40,-36,-32,-28,-24])]:
        assert paths[ia]['dashes'].startswith('[]') and not paths[ig]['dashes'].startswith('[]')
        for grid in grids:
            x=right.x0+grid*(right.x0-left.x0)/60
            current=lambda idx:(bottom-trace_current(paths[idx],x))*300/(bottom-top)
            rows.append(dict(curve=n,plate_V=plate,screen_V=screen,grid_V=grid,
                             jj_plate_mA=current(ia),jj_screen_mA=current(ig)))
    # Right graph gives Ia versus Va at a fixed 250 V screen. For each trace,
    # stay inside its segment endpoints. No screen current is published here.
    left,right=paths[49]['rect'],paths[74]['rect']
    bottom,top=left.y1,paths[43]['rect'].y0
    for index,grid in enumerate([0,-5,-10,-15,-20,-25],79):
        for plate in [20,50,100,175,240]:
            x=left.x0+plate*(right.x0-left.x0)/500
            y=trace_current(paths[index],x)
            rows.append(dict(curve='plate family',plate_V=plate,screen_V=250,grid_V=grid,
                             jj_plate_mA=(bottom-y)*300/(bottom-top)))
    return rows


def probe(rows):
    import spice_runtime as spice
    path=SIM/'models/6ca7s.inc'
    model=path.read_text().rstrip('\x1a\r\n').replace('V(gs)^1.5','URAMP(V(gs))^1.5')
    for row in rows:
        deck=f"""JJ EL34 electrode current comparison
Va a 0 {row['plate_V']}
Vs s 0 {row['screen_V']}
Vg g 0 {row['grid_V']}
X1 a s g 0 6CA7
{model}
.end"""
        spice.load(deck)
        spice.cmd('op')
        for electrode,source in [('plate','va'),('screen','vs')]:
            current=-1000*spice.vector('i('+source+')')[0]
            row['model_'+electrode+'_mA']=current
            if 'jj_'+electrode+'_mA' in row:
                row[electrode+'_error_mA']=current-row['jj_'+electrode+'_mA']
        spice.cmd('destroy all')
    return rows


if __name__=='__main__':
    if sys.argv[1:]==['--probe']:
        print(json.dumps(probe(json.load(sys.stdin)),allow_nan=False))
    else:
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('vendor_pdf',type=Path)
        parser.add_argument('spice_python')
        args=parser.parse_args()
        rows=chart_points(args.vendor_pdf)
        raw=subprocess.check_output([args.spice_python,__file__,'--probe'],
                                    input=json.dumps(rows),text=True)
        rows=json.loads(raw.splitlines()[-1])
        result=dict(checkpoint='CB-204',source=SOURCE,pdf_sha256=PDF_HASH,
                    model_sha256=hashlib.sha256((SIM/'models/6ca7s.inc').read_bytes()).hexdigest(),
                    comparison='static chart curves, 0 V cathode and suppressor',rows=rows)
        (SIM/'jj-el34-transfer.json').write_text(json.dumps(result,indent=1)+'\n')
