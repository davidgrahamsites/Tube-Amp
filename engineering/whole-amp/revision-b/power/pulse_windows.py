"""Reduce the supported 6CA7 model at each solver point. Keep conduction and feed current separate."""
from hashlib import sha256
import numpy as np

REFERENCE='f07b989130021ae471f3edf1d0a2ca7e2c4075a7320999ac918903a57aa734e6'


def nodes(net):
    assert net.count('.SUBCKT 6CA7')==1
    head=net.index('.SUBCKT 6CA7')
    assert sha256(net[head:net.index('.ENDS',head)].encode()).hexdigest()==REFERENCE
    for card in ('R110 sense_A 0 1.0','R111 sense_B 0 1.0',
                 'R41 screen_limited EL34_SA 1874','R42 screen_limited EL34_SB 1874',
                 'R36 GRID_A_FEED EL34_GA 1500.0','R37 GRID_B_FEED EL34_GB 1500.0',
                 'XV5_3 OT_PA EL34_SA EL34_GA K_A 6CA7','XV6_3 OT_PB EL34_SB EL34_GB K_B 6CA7'):
        assert net.splitlines().count(card)==1,card
    return ('grid_a_feed','grid_b_feed','sense_a','sense_b')


def currents(a,s,g):
    # The archived model explicitly labels the low-plate-voltage grid current approximate.
    ratio=.636*np.arctan(a/23.)
    source=np.maximum(0.,s/9.3+.95*g)**1.5
    return .00186*source*ratio,.001518*source*(1.1-ratio),50.e-6*np.maximum(0.,g+1.)**1.5


def segment(t,w,start,stop):
    x=np.r_[start,t[(t>start)&(t<stop)],stop]
    dt=np.diff(x)
    duration=stop-start
    assert np.all(dt>0) and duration>0
    def read(n):return np.interp(x,t,w[n])
    def average(q):return float(np.trapezoid(q,x)/duration)
    def above(q):
        # Linear crossing within a step. Treat flat zero as no positive duration.
        a,b=q[:-1],q[1:]
        frac=((a>0)&(b>0)).astype(float)
        ix=(a>0)!=(b>0)
        frac[ix]=np.maximum(a[ix],b[ix])/abs(b[ix]-a[ix])
        return float(1.e6*np.dot(dt,frac))
    def one(k):
        cath=read('k_'+k)
        a,s,g=[read(name+k)-cath for name in ('ot_p','el34_s','el34_g')]
        ia,ig2,ig1=currents(a,s,g)
        screen=(read('screen_limited')-read('el34_s'+k))/1874.
        grid=(read('grid_'+k+'_feed')-read('el34_g'+k))/1500.
        sense=read('sense_'+k)
        plate=(read('p'+k+'_w')-read('ot_p'+k))/90.52235
        ik=ia+ig2+ig1
        # Compare feedback-free probes against independent device expressions.
        # Account for endpoint displacement currents. Small numerical shunts remain.
        def slope(q):return float((q[-1]-q[0])/duration)
        ck=8.4e-12*slope(a)+15.4e-12*slope(g)
        cp=8.4e-12*slope(a)+1.1e-12*slope(a-g)
        cg=15.4e-12*slope(g)+1.1e-12*slope(g-a)
        return dict(plate_W=average(a*ia),screen_W=average(s*ig2),plate_feed_W=average(a*plate),
            plate_mean_V=average(a),plate_peak_V=float(max(a)),screen_peak_V=float(max(s)),
            cathode_A=average(ik),cathode_peak_A=float(max(ik)),sense_A=average(sense),
            screen_steering_A=average(screen-ig2),grid_max_V=float(max(g)),positive_grid_us=above(g),
            grid_peak_A=float(max(ig1)),grid_charge_C=average(ig1)*duration,
            grid_feed_residual_A=average(grid-ig1)-cg,plate_feed_residual_A=average(plate-ia)-cp,
            cathode_residual_A=average(sense-ik)-ck)
    spk=read('speaker')
    return dict(start_s=start,stop_s=stop,points=len(x),a=one('a'),b=one('b'),Bplus_V=average(read('b_main')),
             total_load_W=average(spk**2)/8,bias_grid_V=average(read('bias_grid')))


def readout(t,w,hz):
    n=2/hz
    windows={'quiet_early':(.1-2*n,.1-n),'quiet_late':(.1-n,.1),'before':(.2,.3),'clipped':(.3,.4),
             'immediate':(.4,.5),'late':(.6,.7)}
    return {name:segment(t,w,*edges) for name,edges in windows.items()}
