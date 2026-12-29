"""Read sparse engineering data from the Eminence plot. Fit passive loads for AC sensitivity only."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np

HOME=Path(__file__).resolve().parents[1]
E=HOME/'evidence'
CATALOG='https://eminence.com/products/ragin_cajun'
IMAGE='https://cdn.shopify.com/s/files/1/0270/8665/1462/files/Ragin_Cajun.png'
PLOT_HASH='af5af12a915665a5633759a1382c6b43c55b7dac10bf11ccb88101d261132718'
# Nameplate parameters. Keep the same motional circuit as the earlier bass check.
RE=7.01
LE=.00038
FS=84.
QMS=11.42
QES=.54
RM=RE*QMS/QES
LM=RM/(2*np.pi*FS*QMS)
CM=QMS/(2*np.pi*FS*RM)
# Read the pale trace on the ohm axis. Restrict the search to the visually identified branch.
# Ignore the sound-level trace. Keep half of the high-band samples out of the fit.
BASS={22:436,40:400,60:326,84:79,100:233,150:384,200:421,250:434}
FIT={300:438,400:437,600:424,800:403,1000:402,1500:380,2000:368,3000:357,4000:340,
     5000:328,6500:308,8000:290,10000:274,12000:257,15000:242,19500:222}
CHECK={350:438,450:434,500:432,700:415,900:400,1250:379,1750:359,1850:359,2500:359,
       3500:346,4500:332,5500:321,6000:313,7500:297,9000:283,11500:260,13500:250,
       14000:245,16500:234,18000:227}


def impedance(j,m):
    series=RE+1./(1./RM+1./(j*LM)+j*CM)+j*m['series_H']
    for branch in m['branches']:
        series+=1./(1./branch['R_ohm']+1./(j*branch['L_H']))
    return series


def point(img,hz,center):
    x=46+707*np.log10(hz/20.)/3.
    ys=[]
    for col in range(round(x)-1,round(x)+2):
        first=max(54,center-10)
        r,g,b=img[first:min(444,center+11),col].T
        hit=(r>200)&(g>132)&(r-g>24)&(r-b>38)&(g-b>3)
        if hit.any():
            ys.append(first+float(np.median(np.nonzero(hit)[0])))
    assert len(ys)>=1,(hz,x)
    y=float(np.median(ys))
    assert abs(y-center)<=7,(hz,y,center)
    return dict(Hz=hz,x_px=float(x),y_px=y,columns=len(ys),magnitude_ohm=8*(200/8)**((444-y)/391))


def fit(points,high):
    from scipy.optimize import least_squares
    f=np.array([a['Hz'] for a in points],float)
    y=np.array([a['magnitude_ohm'] for a in points],float)
    poles=np.array([350.,1250.,4000.,12500.,high])
    def profile(values):
        return dict(name='p'+str(int(high)),series_H=0.,branches=[
            dict(R_ohm=float(r),L_H=float(r/(2*np.pi*h)),Hz=float(h)) for r,h in zip(values,poles)])
    def cost(x):
        return np.log(abs(impedance(2j*np.pi*f,profile(x)))/y)
    z=least_squares(cost,np.array([1.,3.,5.,10.,high/400]),bounds=(.001,2000),gtol=1e-12)
    assert z.success
    return profile(z.x)


def score(group,model):
    f=np.array([a['Hz'] for a in group],float)
    y=np.array([a['magnitude_ohm'] for a in group],float)
    mag=abs(impedance(2j*np.pi*f,model))
    err=100*(mag/y-1.)
    return dict(max_error_pct=float(max(abs(err))),rms_error_pct=float(np.mean(err**2)**.5),
                at_Hz=int(f[np.argmax(abs(err))]),predicted_ohm=mag.tolist())


def run(scratch):
    from PIL import Image
    src=scratch/'cajun-origin.png'
    assert sha256(src.read_bytes()).hexdigest()==PLOT_HASH
    img=np.array(Image.open(src).convert('RGB'),dtype=float)
    assert img.shape==(484,800,3)
    groups={k:[point(img,h,y) for h,y in s.items()] for k,s in [('bass',BASS),('fit',FIT),('check',CHECK)]}
    assert set(FIT).isdisjoint(CHECK)
    models=[dict(name='nominal',series_H=LE,branches=[])]+[fit(groups['fit'],h) for h in (30000.,150000.)]
    for model in models:
        model['scores']={k:score(v,model) for k,v in groups.items()}
        print(model['name'],[(k,round(a['max_error_pct'],3)) for k,a in model['scores'].items()],flush=True)
    old=HOME.parent/'simulation'/'ragin-cajun-bass-load.json'
    doc=dict(release=False,hardware_verified=False,model='Eminence Ragin Cajun, nominal 8 ohms',
      catalog=CATALOG,plot=IMAGE,plot_sha256=PLOT_HASH,
      scope='Right log axis. Plot corners (46,53) and (753,444). 20 Hz to 20 kHz and 8 to 200 ohms. Approximate magnitudes only. No measured phase. The selected upper poles test extrapolation. Do not infer an installed response or thermal limit.',
      driver=dict(Re_ohm=RE,Le_H=LE,Fs_Hz=FS,Qms=QMS,Qes=QES,Rm_ohm=RM,Lm_H=LM,Cm_F=CM),
      plot_samples=groups,models=models,hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),old)})
    (E/'cajun-loads.json').write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
