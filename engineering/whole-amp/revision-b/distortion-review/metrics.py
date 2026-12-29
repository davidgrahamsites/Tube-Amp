"""Analyze contiguous complete sine cycles. Keep a distinct interpolation control."""
import numpy as np
from math import sqrt,log10

def spectrum(samples,n):
    z=np.fft.rfft(samples)[np.arange(1,11)*n]*sqrt(2)/len(samples)
    v=np.abs(z)
    return dict(H1_to_H10_Vrms=v.tolist(),THD_pct=float(100*np.linalg.norm(v[1:])/v[0]),
                fundamental_W=float(v[0]**2/8),total_AC_W=float(np.var(samples)/8),
                mean_V=float(np.mean(samples)),phase_deg=np.angle(z,deg=True).tolist())

def crest(y):
    """Fraction of a cycle around the largest peak within 2% of that peak."""
    i=int(np.argmax(y))
    z=np.roll(y,-i)
    cutoff=.98*z[0]
    def edge(a):
        k=int(np.flatnonzero(a<cutoff)[0])
        return k-1+float((cutoff-a[k-1])/(a[k]-a[k-1]))
    return (edge(z)+edge(np.r_[z[0],z[:0:-1]]))*100/len(z)

def measure(t,w,step,end,level,ch):
    n=10 if end==.05 else 100
    f=1000
    y=[]
    assert np.all(np.diff(t)>0) and t[0]<=end-2*n/f and t[-1]>=end-1e-9
    for stop in (end-n/f,end):
        grid=stop+(np.arange(n*256)/256-n)/f
        source=np.interp(grid,t,w['pickup'])
        ref=np.interp(grid,t,np.sin(2*np.pi*f*t)*level/1000)
        ideal=np.sin(2*np.pi*f*grid)*level/1000
        assert max(abs(ref-source))<1e-8
        assert spectrum(ideal,n)['THD_pct']<1e-9
        out=np.interp(grid,t,w['speaker'])
        s=spectrum(out,n)
        avg=out.reshape(n,256).mean(axis=0)-np.mean(out)
        k=(t>=stop-n/f)&(t<stop)
        vp=[float(np.max(w['el34_g'+j][k]-w['k_'+j][k])) for j in 'ab']
        top,bottom=crest(avg),crest(-avg)
        s.update(end_s=stop,positive_crest_pct=top,negative_crest_pct=bottom,
                 source=spectrum(source,n),ideal_at_vertices=spectrum(ref,n),
                 gain_dB=20*log10(s['H1_to_H10_Vrms'][0]*sqrt(2)*1000/level),
                 grid_to_cathode_peak_V=vp)
        y.append(s)
    return dict(channel=ch,input_mVpk=level,steps=step,stop_s=end,cycles=n,
                samples=len(t),fixture=str(w['fixture']),windows=y,
                phase_average_V=avg.tolist())

def limits(a,b):
    assert (a['fixture'],a['stop_s'])==(b['fixture'],b['stop_s'])
    v=[*a['windows'],*b['windows']]
    fields={'power_span_W':'fundamental_W','THD_span_points':'THD_pct'}
    d={k:max(r[f] for r in v)-min(r[f] for r in v) for k,f in fields.items()}
    d.update(within_span=all(x<=.025 for x in d.values()))
    return d

def markers(series):
    """Bracket all directional crossings. Withhold a robust bracket if either endpoint straddles."""
    result=[]
    ref=next(s for s in series if s['input_mVpk']==(.13 if series[0]['channel']=='drive' else 2.))
    for row in series:
        ws=row['runs']
        for run,base in zip(ws,ref['runs'],strict=True):
            for r,b in zip(run['windows'],base['windows'],strict=True):
                r['compression_dB']=b['gain_dB']-r['gain_dB']
                r['widest_crest_pct']=max(r['positive_crest_pct'],r['negative_crest_pct'])
                r['grid_max_V']=max(r['grid_to_cathode_peak_V'])
    for key,limit in [('THD_pct',1.),('THD_pct',5.),('compression_dB',1.),
                      ('widest_crest_pct',12.),('grid_max_V',-1.)]:
        for a,b in zip(series,series[1:]):
            group=[[w[key] for r in s['runs'] for w in r['windows']] for s in (a,b)]
            directions=[int(x<limit<=y)-int(y<limit<=x) for x,y in zip(*group,strict=True)]
            if not any(directions):
                continue
            result.append(dict(channel=a['channel'],key=key,threshold=limit,
                agreement=len(set(directions))==1,within_span=a['within_span'] and b['within_span'],
                direction_by_window=directions,
                power_W=[s['runs'][-1]['windows'][-1]['fundamental_W'] for s in (a,b)],
                input_mVpk=[s['input_mVpk'] for s in (a,b)],endpoint_values=group))
    return result
