"""Resolve spring drive and pickup returns separately and measure simultaneous electrical feedthrough."""
from pathlib import Path
import sys
import json
from itertools import product
import numpy as np
import return_model as rm

F=np.arange(20,20001,20)
K=49
J=2j*np.pi*F
LI=np.sqrt(600**2-76**2)/(2*np.pi*1000)
LO=np.sqrt(2250**2-235**2)/(2*np.pi*1000)
PORTS=('fx_return','send_in','drybuf','sendw','driver','drivecap','tankin','ti','recin','recfb','recout','ref6','ref7','tankout')
REF={'unshared':(0,0,0.),'frozen':(.038763,.053934,0.),'trial':(.001,.001,5e-9),
     'induction':(.001,.001,100e-9),'one_bad_contact':(.050,.050,5e-9)}
SOURCE=1.35


def layout(original,which,excite='pedal',fault='normal',res=220,trim=.25):
    r6,r7,lk=REF[which]
    d=rm.replace(rm.replace(original,'R41',1874),'R42',1874)
    d=rm.replace(d,'R605',res)
    d=rm.replace(d,'Rtrimtop',max(.1,1e5*(1-trim)))
    d=rm.replace(d,'Rtrimbottom',1e5*trim)
    def sub(a,b):
        nonlocal d
        d=rm.trial.change(d,a,b)
    sub('VINPUT pedal 0 DC 0 AC 1','VINPUT pedal 0 DC 0 AC '+str(int(excite=='pedal')))
    sub('VTANK tanksrc 0 DC 0 SIN(0 0.0 1000 0 0 0)','VTANK tanksrc 0 DC 0 AC '+str(int(excite=='pickup')))
    sub('R606 recin 0 220k','R606 recin ref6 220k')
    sub('R607 recfb 0 1k','R607 recfb ref7 1k')
    sub('C603 drivecap tankin 2.2u','C603 drivecap drive_c 2.2u\nVdrvI drive_c tankin 0')
    if fault=='open':
        d=rm.replace(d,'RTANK',1e12)
    elif fault=='short':
        sub('.end','Rfault tankin 0 .05\n.end')
    # Keep the pickup source referenced to JR3.2. Shift the two amplifier references by the
    # measured DC transfer term and one assumed mutual inductance. Do not add that L to the tank.
    sub('.end',f'H6 ref6 common VdrvI {-r6}\nH7 ref7 common VdrvI {-r7}\nFlink common 0 VdrvI 1\nLlink common 0 {max(lk,1e-16)}\n.end')
    return d


def sweep(d):
    sp=rm.m.sp
    sp.load(d)
    try:
        sp.cmd('op')
        sp.cmd('ac lin 1000 20 20000')
        out={p:np.array(sp.vector(f'v({p})')) for p in PORTS}
        out['A']=np.array(sp.vector('vdrvi#branch'))
        np.testing.assert_allclose(np.real(sp.vector('frequency')),F,rtol=0,atol=1e-6)
        assert all(np.isfinite(z).all() for z in out.values())
        return out
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def peak(x):
    idx=np.argmax(abs(x))
    return dict(peak=float(abs(x[idx])),Hz=int(F[idx]),at_1k=float(abs(x[K])))


def tank_load(dry):
    rows=[]
    # Ideal 100 k linear divider across the drive side. Use the exact modeled driver voltage
    # as a Thevenin stimulus. Changing load does not include extra driver clipping.
    for r,trim,fault,tol,coil in product((220,470,680,1000),(.10,.25,.50,1.),('normal','short','open'),(-1,1),(.5,1.,1.5)):
        if fault!='normal' and coil!=1:
            continue
        z={'normal':76+J*LI*coil,'short':.05,'open':1e12}[fault]
        drive=SOURCE*dry['driver']*trim/.25
        imped=r*(1-.01)+1/(J*2.2e-6*(1+tol*.05))+z
        amps=drive/imped
        feed=amps+drive/20000
        rows.append(dict(res_ohm=r,trim=trim,fault=fault,C_fraction=.05*tol,L_fraction=coil,
                        coil_A=peak(amps),stage_A=peak(feed),source_V=peak(drive),
                        resistor_W=float(max(abs(amps))**2*r*.99/2),film_V=peak(amps/(J*2.2e-6*(1+tol*.05))),
                        copper_W=float(max(abs(amps))**2*76/2) if fault=='normal' else None))
    return rows


def run(folder):
    base,leg,y=rm.make(rm.original(folder))
    rows=[]
    for key,ex,fault,r,trim in [('unshared','pickup','normal',220,.25)]+[(k,'pedal','normal',220,.25) for k in REF]+[
             ('trial','pedal','short',220,.25),('trial','pedal','open',220,.25),
             ('trial','pedal','short',1000,1.),('trial','pedal','normal',1000,.25),('trial','pedal','normal',1000,.5)]:
        deck=layout(base,key,ex,fault,r,trim)
        o=sweep(deck)
        if ex=='pickup':
            ref=o['recout']
            refhash=rm.fixture_hash(deck)
            assert min(abs(ref))>1.
            continue
        if key=='unshared':
            clean=o
        change=(o['recout']-clean['recout'])/ref*SOURCE
        z={'normal':76+J*LI,'open':1e12+J*LI,'short':.05*(76+J*LI)/(.05+76+J*LI)}[fault]
        expected=o['driver']/(r+1/(J*2.2e-6)+z)
        error=float(max(abs(expected-o['A'])))
        assert error<2e-7,error
        static6,static7,lk=REF[key]
        for nm,static in (('ref6',static6),('ref7',static7)):
            assert max(abs(o[nm]+o['A']*(static+J*lk)))<1e-8
        rec=dict(key=key,sha256=rm.fixture_hash(deck),fault=fault,R605_ohm=r,trim=trim,integrity_A=error,
                 coil_A=peak(o['A']*SOURCE),driver_A=peak((o['A']+o['driver']/20000)*SOURCE),
                 driver_V=peak(o['driver']*SOURCE),drop6_V=peak(o['ref6']*SOURCE),drop7_V=peak(o['ref7']*SOURCE),
                 equivalent_pickup_V=peak(change),recovery_out_difference_V=peak(change*ref),
                 equivalent_uV_per_mA=peak(1000*change/(o['A']*SOURCE)) if fault!='open' else None)
        rows.append(rec)
        print(key,fault,r,trim,rec['coil_A']['peak'],rec['equivalent_pickup_V']['peak'],flush=True)
    levels=tank_load(clean)
    pulse=[]
    for r in (220,470,680,1000):
        small=r*.99
        pulse.append(dict(R605_ohm=r,short_18V_A=18/small,short_18V_sine_W=18**2/2/small,
                     reversal_36V_A=36/small,capacitor_energy_36V_J=.5*2.31e-6*36**2))
    result=dict(measured_tank=False,hardware_verified=False,LI_H=LI,LO_H=LO,reference=REF,calibration_Vrms=y,
          method='Linearize the return with both screen resistors at 1874 ohms. Hold the electrical pickup source at zero. Drive the 220 ohm branch, or its 1 k candidate. Shift the two reference nodes. Divide the recovery output difference by the independently injected pickup transfer. Simulate 20 Hz through 20 kHz in 20 Hz steps. Scale to 1.35 V peak without compression.',
          omissions='No magnetic or acoustic transfer, cable pickup, transformer saturation, driver current limiting, case bond, installed foil or actual drive rating. The 18 V source is a separate stress ceiling. Open and short mean the tank input jack. The tables show demand, not delivered current.',
          scale_Vpk=SOURCE,pickup_deck_sha256=refhash,ac=rows,loads=levels,stress=pulse)
    (rm.m.OUT/'tank.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    run(Path(sys.argv[1]))
