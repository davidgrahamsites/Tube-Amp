"""Fit passive speaker impedances to sampled points on Horváth's free-air magnitude plot."""
import argparse
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

from check_speaker_resonance_load import RE, RM, LM, CM, FS, SIM, MEASUREMENTS

PLOT = MEASUREMENTS.removesuffix('.html')+'_data/celestion-seventy-80-impedance-free-air-log.png'
IMAGE_HASH='c0506ae4f33ec3d510ab0f222468822bdc67f6b29953ff8a85c1f6c252d03765'
FIT=(300,500,1000,2000,5000,10000,20000)
CHECK=(400,700,1500,3000,7000,15000)


def read_points(path):
    assert sha256(path.read_bytes()).hexdigest()==IMAGE_HASH
    img=np.asarray(Image.open(path).convert('RGB'),dtype=float)
    assert img.shape[:2]==(388,660)
    blue=(img[:,:,2]-img[:,:,0]>100)&(img[:,:,2]-img[:,:,1]>100)
    values={}
    for hz in (*FIT,*CHECK):
        x=round(35+594*math.log(hz/20)/math.log(1000))
        y,dx=np.where(blue[:330,max(35,x-1):min(630,x+2)])
        assert y.size
        values[hz]=10*2**((250-np.median(y))/54)
    return values


def impedance(hz, poles, resistance):
    jw=2j*np.pi*np.asarray(hz)
    series=RE+1/(1/RM+1/(jw*LM)+jw*CM)
    for f,r in zip(poles,resistance):
        series+=r*jw/(2*np.pi*f+jw)
    return series


def fit_model(samples,last_pole):
    poles=[350.,2200.,10000.,last_pole]
    target=np.array([samples[f] for f in FIT])
    jw=2j*np.pi*np.array(FIT)
    basis=np.array([jw/(2*np.pi*f+jw) for f in poles])
    motor=impedance(FIT,[],[])
    def best(candidates):
        gains=np.abs(motor+candidates@basis)
        score=np.mean(np.log(gains/target)**2,axis=1)
        return candidates[np.argmin(score)]
    coarse=product((0,1,2,4,6,8),(0,2,4,6,8,12),(0,3,6,12,18,24,32),(0,12,24,48,75,100,125,150,200,250))
    resistance=best(np.array(list(coarse),dtype=float))
    offsets=np.array(list(product(range(-2,3),repeat=4)))
    for level in range(9):
        step=np.array([2,4,8,25])/2**level
        resistance=best(np.maximum(0,resistance+offsets*step))
    terms=[dict(pole_Hz=f,R_ohm=r,L_H=r/(2*math.pi*f)) for f,r in zip(poles,resistance) if r>.001]
    pts=[]
    for f in sorted(samples):
        z=impedance(f,[v['pole_Hz'] for v in terms],[v['R_ohm'] for v in terms])
        pts.append(dict(hz=f,use='fit' if f in FIT else 'holdout',graph_ohm=samples[f],
                        magnitude_ohm=abs(z),phase_deg=np.angle(z,deg=True),
                        error_pct=100*(abs(z)/samples[f]-1)))
    peak_abs=abs(impedance(FS,[v['pole_Hz'] for v in terms],[v['R_ohm'] for v in terms]))
    return dict(high_pole_Hz=last_pole,branches=terms,points=pts,at_94Hz_ohm=peak_abs)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('impedance_plot',type=Path)
    args=parser.parse_args()
    points=read_points(args.impedance_plot)
    result=dict(checkpoint='CB-365',hardware_verified=False,source=MEASUREMENTS,plot=PLOT,plot_sha256=IMAGE_HASH,
                pixel_axes=dict(x20Hz=35,x20kHz=629,y10ohm=250,pixels_per_impedance_octave=54),
                scope='One free-air sample, magnitude only through 20 kHz. Two passive continuations test the '
                      'unmeasured ultrasonic impedance. Their phase and above-band response are assumptions.',
                models=[fit_model(points,f) for f in (25000.,100000.)])
    (SIM/'speaker-impedance-band.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
