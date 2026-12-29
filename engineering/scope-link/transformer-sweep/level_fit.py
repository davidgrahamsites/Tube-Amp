"""Offline CH1 level check. Uses original records after the scope's one-record delay."""
from pathlib import Path
import csv, json, sys
from statistics import median as med
import numpy as np
from PIL import Image
from fit_input import estimate, save_table

# Measured 50.0 mV/div CH1 label on the Siglent display.
FIFTY=[39,69,69,69,57,0,62,81,73,69,62,0,96,0,62,81,73,69,62,0,124,4,124,4,120,0,31]


def metrics(x, k):
    if x.shape != (15000,) or x.min()==0 or x.max()==255:
        raise ValueError("Bad record or code at limit")
    x=x.astype(float)-x.mean()
    def spectrum(window):
        return np.abs(np.fft.rfft(x*window))*np.sqrt(2)/window.sum()
    bins=spectrum(np.ones(len(x)))
    h=bins[k:11*k:k]
    w=spectrum(np.hanning(len(x)))[k:11*k:k]
    return dict(peak_bin=int(np.argmax(bins)),f1_code=h[0],h2_10_code=np.linalg.norm(h[1:]),
                h2_5_code=np.linalg.norm(h[1:5]),window_code=np.linalg.norm(w[1:]),window_f1=w[0],
                residual_code=np.sqrt(max(0,np.mean(x**2)-h[0]**2)),
                **{f'h{i+1}_code':a for i,a in enumerate(h) if i})


def read(folder,partial=False,zoom=False):
    records,steps,seen=[],[],set()
    for row in csv.DictReader((folder/'schedule.csv').open()):
        key=row['step']
        us=int(row['us_per_div'])
        mv=int(row['set_mVpp'])
        assert row['hz']=='1000' and us in (250,1000) and 0<=mv<=358
        k=us*12//1000
        if partial and not (folder/f'{key}.png').exists(): break
        one,two=json.loads((folder/f'{key}.json').read_text())
        assert one['channel']==1 and two['channel']==2 and not two['outputOn']
        assert one['outputOn']==bool(mv)
        if mv:
            assert one['frequencyHz']==1000 and one['offsetV']==0 and one['loadOhms']=='High Z'
            assert one['waveform']=='SIN' and one['unit']=='VPP' and abs(one['amplitude']*1000-mv)<0.501
        batch=[]
        for p in sorted(folder.glob(f'{key}-[0-9][0-9].bin')):
            data=p.read_bytes()
            if data in seen: continue
            seen.add(data)
            m=metrics(np.frombuffer(data,np.uint8),k)
            assert (m['peak_bin']==k and m['f1_code']>2) if mv else m['f1_code']<0.6
            if mv:
                for name in ('h2_10','h2_5','h2','h3','h4','h5','h6','h7','h8','h9','h10','residual'):
                    m[name+'_pct']=m[name+'_code']*100/m['f1_code']
                m['window_pct']=100*m['window_code']/m['window_f1']
            rec=dict(**row,file=p.name,**m)
            batch.append(rec)
            records.append(rec)
        assert len(batch)>=5
        item=dict(**row,n=len(batch))
        for name in m: item[name]=med(b[name] for b in batch)
        if mv:
            item['scale']=item['f1_code']/mv
            item['spread_pct']=np.ptp([b['f1_code'] for b in batch])*100/item['f1_code']
            item['min_pct']=min(b['h2_10_pct'] for b in batch)
            item['max_pct']=max(b['h2_10_pct'] for b in batch)
            views=[]
            options=dict(step_v=0.05/25,glyph=FIFTY) if zoom else {}
            for txt in (key,key+'-settle'):
                with Image.open(folder/(txt+'.png')) as img:
                    try: v=estimate(img,1000,us,width=7 if us==250 else 18,**options)
                    except ValueError: continue
                    if v['flag']=='ok': views.append(v['rms']*1000)
            if views: item['lcd_mVrms']=med(views)
        steps.append(item)
    for r in steps:
        if 'scale' in r:
            ref=next((i for i in steps if i['us_per_div']==r['us_per_div'] and i['set_mVpp']=='100'),None)
            if partial and ref is None: continue
            r['tracking_dB']=20*np.log10(r['scale']/ref['scale'])
    return steps,records


if __name__=='__main__':
    folder=Path(sys.argv[1])
    partial='--preview' in sys.argv[2:]
    zoom='--zoom' in sys.argv[2:]
    steps,records=read(folder,partial,zoom)
    for r in steps:
        print(r['step'],r['set_mVpp'],r['n'], ' '.join('%7.3f'%r[x] for x in
              ('f1_code','lcd_mVrms','tracking_dB','h2_pct','h3_pct','h2_5_pct','h2_10_pct','window_pct','h2_10_code') if x in r))
    if not partial:
        for file in ('before','after'):
            assert [ch['outputOn'] for ch in json.loads((folder/(file+'.json')).read_text())]==[False,False]
        state=json.loads((folder/'independent.jsonl').read_text())['reading']
        assert [ch['outputOn'] for ch in state]==[False,False]
        groups=[int(r['set_mVpp']) for r in steps]
        if zoom:
            assert groups in [[0,50,100,200,300,350,0],[0,100,200,350,358,350,200,0]]
        else:
            assert groups==[0,100,150,200,250,300,330,350,358,300,200,100,0,0,100,200,300,350,358,200,0]
        save_table(folder/'levels.csv',steps)
        save_table(folder/'captures.csv',records)

