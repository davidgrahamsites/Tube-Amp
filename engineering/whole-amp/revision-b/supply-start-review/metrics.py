"""Reduce synchronized B1 voltage and current traces to engineering checks."""
import numpy as np
from supply import STOP, LOSS, OFF, RETURN, BLOCK, RETRY


def measure(row,t,x):
    main=x['main']
    screen=x['screen']
    ht=np.maximum.reduce([abs(x[q]) for q in ('va','vb','vt')])
    rect=np.maximum(x['charge']-x['hv_a'],x['charge']-x['hv_b'])
    cap=np.maximum(x['cup']-x['centre'],x['clo'])
    bias=np.maximum.reduce([abs(x[q]) for q in ('bias_raw','bias_filter','bias_store')])
    winding=abs(x['vsense5'])
    def region(lo,hi):
        m=(t>=lo)&(t<hi)
        def top(a):return float(np.max(a[m]))
        def mean(a):return float(np.trapezoid(a[m],t[m])/(t[m][-1]-t[m][0]))
        return dict(main_V=top(main),screen_V=top(screen),pre_V=top(x['pre']),early_V=top(x['early']),
            screenreg_V=top(x['screenreg']),screenmon_V=top(x['screenmon']),
            bias_V=top(bias),pair_reverse_V=top(rect),cap5_V=top(cap),port_V=top(x['port']),
            main_min_V=-top(-main),main_mean_V=mean(main),screen_mean_V=mean(screen),
            charge_gap_V=top(abs(x['charge']-main)),choke_gap_V=top(abs(main-screen)),
            winding_peak_A=top(ht),winding_rms_A=mean(ht**2)**.5,
            heater5_peak_A=top(winding),heater5_rms_A=mean(winding**2)**.5,
            guard_A=top(x['vguard']),ct_peak_A=top(abs(x['htct']))/.1,
            winding6_rms_V=mean(x['heater']**2)**.5)
    windows={'full':(0,STOP+1e-6),'missing':(0,7),'warm':(LOSS-.1,LOSS),'shed':(LOSS,8.8),
             'pre_cut':(OFF-.1,OFF),'forced':(RETURN,9.7),'pre_block':(BLOCK-.1,BLOCK),
             'blocked':(RETRY,STOP),'first_cycle':(0,1/row['Hz']),
             'return_cycle':(RETURN,RETURN+1/row['Hz'])}
    for k,win in windows.items():
        if win[0]<t[-1]:row[k]=region(*win)
    row['stored_V']={k:float(np.interp(u,t,main)) for k,u in [('return',RETURN),('retry',RETRY),('end',t[-1])] if u<=t[-1]+1e-8}
    if t[-1] <= 9.700001:
        refill=(t>=RETURN)&(t<=9.7)
        row['rearm_ohm_J']=float(np.trapezoid(.68*winding[refill]**2,t[refill]))
        row['restart_port_min_V']=float(min(x['port'][refill]))
    for j,r in [('29',.05),('30',.5)]:
        i=x['vcan'+j]
        y=x['can'+j]
        q=56e-6*(y[-1]-y[0])
        row['C'+j]=dict(peak_V=float(max(y)),peak_A=float(max(abs(i))),
            kvl_V=float(max(abs(main-y-r*i))),charge_error_C=float(np.trapezoid(i,t)-q),
            charge_C=float(q))

