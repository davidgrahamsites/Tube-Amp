"""Organize the fixed and individually adjusted sensitivity comparisons."""
import numpy as np
import fitted
import variation
import calibration
import population

# 267 ohms in parallel with 1 kilohm plus 499 ohms.
DUAL=[267.,267*1499/1766]
HALF=[316.,287.]


def screen(fits,levels,limits,boards):
    steps=np.arange(-48,15)*.01
    options=[]
    for pad in (0.,.05,.10):
        data=[fitted.grid(boards,fit,n,pad,steps)for fit,n in zip(fits,('heavier','lighter'),strict=True)]
        for wide in (False,True):
            spread=dict(package=100. if wide else 35.,switch=12.5 if wide else 2.,
                        resistor=.0015,wiper=57.75)
            for count,cap,shunts in [(1,470,DUAL),(1,390,DUAL),(2,470,HALF),(2,390,HALF)]:
                r=variation.trial(fits,levels,limits,data,steps,count,cap,spread,shunts)
                r.update(residual_pF=pad,wide=wide)
                options.append(r)
    return options


def calibration_trials(fits,levels,limits,boards):
    # Include the common correction failure and two alternatives. A cold ratio selects each Cg value.
    m=calibration.models(fits,boards,.1)
    output=[]
    for count,cap,on,shunts in ((1,470,12.5,DUAL),(1,390,12.5,DUAL),
             (2,390,12.5,HALF),(2,2200,1.25,HALF),(1,470,12.5,[0.,0.])):
        for error in (0.,.0005,.001):
            spread=dict(count=count,cap=cap,max_on=on,package=100.,switch=on,resistor=.0015,wiper=57.75)
            output.append(calibration.run(fits,levels,limits,boards,m,spread,shunts,error,error))
    return output


def summarize(x):
    rows=x['rows']
    pair=lambda key:[min(t[key][0]for t in rows),max(t[key][1]for t in rows)]
    return dict(error=x['gain_error'],cases=x['cases'],wiper_error_ohm=x['wiper_error_ohm'],
       shift_pF=pair('shift_pF'),wiper_ohm=pair('wiper_ohm'),
       low_high_mV=[min(t['worst']['margin_mV']for t in rows[i::2])for i in (0,1)])


def run(fits,levels,limits,boards):
    examples=screen(fits,levels,limits,boards)
    ratio=calibration_trials(fits,levels,limits,boards)
    checks=[]
    for error,wiper in ((0.,57.75),(.0005,57.75),(.0008,57.75),(.001,57.75),(.0012,57.75),(.0005,90.75)):
        data=population.run(fits,levels,limits,boards,error,wiper)
        if error==.0005 and wiper==57.75: full=data
        checks.append(summarize(data))
    return dict(fixed=examples,corrected=ratio,full=full,summary=checks)
