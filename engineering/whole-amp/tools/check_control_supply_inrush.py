"""Read the LRS-50-24 manufacturer's 230 V scope trace and compare the inlet fuse screen."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

from check_preamp_local_cut import SIM

SOURCE='https://www.meanwell.com/Upload/PDF/LRS-50/LRS-50-24-rpt.pdf'
SHA='d5ae7452844c863a531766478fa8253be80089671653d3d8d3f0c17becc99f3b'


def read_trace(pdf):
    assert sha256(pdf.read_bytes()).hexdigest()==SHA
    with TemporaryDirectory() as tmp:
        prefix=Path(tmp)/'image'
        subprocess.run(['pdfimages','-f','5','-l','5','-png',str(pdf),str(prefix)],check=True)
        image=np.asarray(Image.open(Path(tmp)/'image-003.png').convert('RGB'))
    assert image.shape==(310,401,3)
    # Channel 4 is bright green. The scope cursors and time-axis dots
    # obscure a few columns; interpolate those columns only.
    mask=(image[:,:,1]==255)&(image[:,:,0]<=34)&(image[:,:,2]<=34)
    x=np.arange(28,316)
    top=[]; bottom=[]
    for column in x:
        ys=np.flatnonzero(mask[165:248,column])+165
        top.append(min(ys) if ys.size else np.nan)
        bottom.append(max(ys) if ys.size else np.nan)
    ok=np.isfinite(top)
    missing=x[~ok].tolist()
    assert {111,173,185}.issubset(missing) and len(missing)<15
    high_trace=np.interp(x,x[ok],np.asarray(top)[ok])
    low_trace=np.interp(x,x[ok],np.asarray(bottom)[ok])
    centre=(high_trace+low_trace)/2
    zero=float(np.median(centre[(x<96)|(x>275)]))
    # Ten horizontal and eight vertical divisions. Channel scale is 12 V
    # per division and the probe factor in the report is 1 volt per ampere.
    xdiv=(329-16)/10
    ydiv=(273-21)/8
    dt=.000400/xdiv
    current=(zero-centre)*12/ydiv
    low_I=np.maximum(0,(zero-1-low_trace)*12/(ydiv+.25))
    high_I=(np.maximum(np.abs(zero-high_trace),np.abs(zero-low_trace))+1)*12/(ydiv-.25)
    nominal=float(np.trapezoid(current**2,dx=dt))
    lower=float(np.trapezoid(low_I**2,dx=.0004/(xdiv+.25)))
    upper=float(np.trapezoid(high_I**2,dx=.0004/(xdiv-.25)))
    assert lower<nominal<upper and abs(max(current)-24.5)<1
    above=np.flatnonzero(current>1.)
    return dict(visible_window_s=(x[-1]-x[0])*dt,missing_columns=missing,zero_y_pixels=zero,
                horizontal_division_px=xdiv,vertical_division_px=ydiv,
                duration_above_1A_s=float((above[-1]-above[0])*dt),
                digitized_peak_A=float(max(current)),reported_peak_A=24.5,
                integral_A2s=nominal,raster_sensitivity_A2s=[lower,upper],
                same_shape_at_45A_A2s=nominal*(45/24.5)**2,
                same_shape_upper_raster_at_45A_A2s=upper*(45/24.5)**2,
                points=[dict(time_from_trigger_us=round((int(c)-111)*dt*1e6,2),current_A=round(float(i),3))
                        for c,i in zip(x[::4],current[::4])])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manufacturer_report',type=Path)
    trace=read_trace(parser.parse_args().manufacturer_report)
    earlier=json.loads((SIM/'control-supply-total.json').read_text())
    inlet=next(m for m in earlier['inlet'] if m['selector_V']==220)
    mode=next(m for m in json.loads((SIM/'inlet-fuse-screen.json').read_text())['modes'] if m['selector_V']==220)
    t2=mode['T2_bank_A2s']
    t1=mode['known_disjoint_100ms_A2s']-t2
    comparisons=[]
    for fuse,old in zip(mode['candidates'],inlet['unknown_input_pulse_trials'],strict=True):
        assert fuse['part']==old['part']
        entries={}
        for label,energy in (('observed_upper',trace['raster_sensitivity_A2s'][1]),
                             ('scaled_45A_shape',trace['same_shape_upper_raster_at_45A_A2s'])):
            combined=t1+(t2**.5+energy**.5)**2
            entries[label]=dict(combined_A2s=combined,remaining_A2s=fuse['example_budget_A2s']-combined)
        comparisons.append(dict(part=fuse['part'],rating_A=fuse['rating_A'],**entries))
    result=dict(checkpoint='CB-342',hardware_verified=False,source=SOURCE,source_sha256=SHA,
                test=dict(mains_V=230,frequency_Hz=50,ambient_C=25,load='full load',page=5),
                trace=trace,comparison_at_220_setting=comparisons,
                scope='Manufacturer test on one standalone supply. Scope capture is part of a cold start, '
                      'not the full 100 ms input event. Digitization sensitivity includes the stroke, +/-1 '
                      'pixel baseline and +/-0.25 pixel/division. Scaling the measured trace to 45 A keeps '
                      'its shape artificially fixed. No 115/120 V current waveform was reported. '
                      'Toroid magnetizing current, later cycles, short-circuit clearing and installed heat remain open.')
    (SIM/'control-supply-inrush.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
