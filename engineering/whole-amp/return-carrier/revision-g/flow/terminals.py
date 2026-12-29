"""Assign signed current coefficients to package terminals. Positive current enters the board."""
import numpy as np
from sources import ID,read


def groups(q):
    data=read(ID)['components']
    src=q['feed_A']
    raw=q['raw_A']
    j=q['J2_A']
    vp=q['VP_A']
    m=np.asarray(q['moments'])
    ip,im,low,cp,cn,vbus,dc=np.eye(7)
    ac=vbus-dc*m[5,-1]
    result={}
    def save(name,terms):
        assert name not in result
        t={}
        for key,value in terms.items():
            for ref in key.split('+'):
                r,n=ref.split('.')
                assert data[r]['pins'][n]==name,(ref,name,data[r]['pins'][n])
            t[key]=value if isinstance(value,np.ndarray)else dc*value
        err=sum(t.values())
        assert abs(err@m@err)<1.e-13,(name,err)
        assert len(t)>=2
        result[name]=t
    def pair(name,a,b,amps):
        save(name,{a:amps,b:-amps})
    # The load pair is floating. The return through each 680 nF capacitor is a separate branch.
    pair('OUTPL','U2.23','L1.1',ip)
    pair('OUTNL','U2.21','L2.1',im)
    save('LO_P',{'L1.2':ip,'C17.1':-cp,'J3.1':-low})
    save('LO_N',{'L2.2':im,'C18.1':-cn,'J3.2':low})
    # Supply budget. The DC components are comparison allowances. PWM current returns through C20.
    sw=raw['switch_iq']
    charge=raw['VA']
    v3=src['logic']
    led=src['LED']
    pair('IN3','R121.2','U12.1',v3)
    save('RAW',{'J2.1':j,'U5.5':-vp-sw,'R30.1':-raw['switch_divider'],
        'D2.2':-charge,'R149.1':-raw['raw_trip']})
    bridge=src['bridge']+src['field']
    out={'U5.6':vp,'C20.1':ac,'U2.18+U2.19':-ac-bridge*dc,'U2.17':-src['analog'],
        'R121.1':-v3,'U10.3':-led,'R175.1':-src['PARK'],'R200.1':-src['VP_sense'],
        'R210.1':-src['reference'],'R8.1':-src['drive']/4,'R9.1':-src['drive']/4,
        'U11.3':-src['comparators']-src['drive']/2,'J7.1':-src['divider']}
    gnd={'J2.2':-j,'C17.2':cp,'C18.2':cn,'C20.2':-ac,'U5.8':sw,'R37.2':raw['switch_divider'],
        'R111.2':raw['raw_trip'],'R2.2':src['divider'],'R177.2':src['PARK']/2,'R178.2':src['PARK']/2,
        'R208.2':src['VP_sense'],'R213.2':src['reference'],'U11.12':src['comparators'],
        'R16.2':src['drive']/4,'R100.2':src['drive']/4,'R101.2':src['drive']/4,
        'U2.22+U2.25+U2.28+U2.33':ac-cp-cn+dc*(bridge+src['analog']+src['drive']/4),
        'Q6.2':led}
    for r in ('C21','C24','C27','C28'):
        out[r+'.1']=-src['bulk']/4
        gnd[r+'.2']=src['bulk']/4
    save('VP',out)
    # The five local reservoirs share the unused VA allowance as a heat-location sensitivity.
    pair('RAA_1','R102.2','R103.1',charge/3)
    pair('RAB_1','R104.2','R105.1',charge/3)
    pair('RAC_1','R107.2','R108.1',charge/3)
    save('CHARGE',{'D2.1':charge,'R102.1':-charge/3,'R104.1':-charge/3,'R107.1':-charge/3})
    va={'R103.2':charge/3,'R105.2':charge/3,'R108.2':charge/3,'U1.8':-q['filter_A']}
    gnd['U1.4']=q['filter_A']
    for r in ['U3','U4','U7']:
        va[r+'.5']=-13.e-6/3
        gnd[r+'.2']=13.e-6/3
    for r,t in [('R183','Q7'),('R184','Q8')]:
        va[r+'.1']=-q['J2_V']/99000
        gnd[t+'.2']=q['J2_V']/99000
    common=sum(va.values())/5
    for n in range(100,105):
        va[f'C{n}.1']=-common
        gnd[f'C{n}.2']=common
    save('VA',va)
    logic={'U12.5':v3}
    for ref,i in q['V3_loads_A'].items():
        if ref=='R110':continue
        if ref.startswith('U'):
            pin='6'if '3808'in data[ref]['value']else '14'
            ret='2'if pin=='6'else '7'
            logic[ref+'.'+pin]=-i
            gnd[ref+'.'+ret]=gnd.get(ref+'.'+ret,0.)+i
        elif ref=='R109':
            logic['R109.1']=-2*i
            gnd['R110.2']=2*i
        elif ref in ('R123','R124','R125'):
            logic[ref+'.1']=-i
            gnd['R'+str(int(ref[1:])-7)+'.2']=i
        else:
            logic[ref+'.1']=-i
            t='U'+str([13,14,15,16,23,24,25][int(ref[1:])-168])+'.2'
            gnd[t]=gnd.get(t,0.)+i
    save('V3',logic)
    save('GND',gnd)
    # Include all four current-setting paths. U10.2 and the tab have the same electrical pin.
    iset=q['SET_A']
    pair('ISET','U10.1','R188.1',iset)
    pair('RS10_1','R188.2','R190.1',iset)
    base=led-iset
    outputs={'U10.2':base}
    meet={'R190.2':iset}
    string={}
    for n in [166,167,189,191]:
        outputs[f'R{n}.1']=-base/4
        meet[f'R{n}.2']=base/4
    save('IOUT',outputs)
    for n in range(4):
        r=158+2*n
        meet[f'R{r}.1']=-led/4
        pair(f'RL{n+1}_1',f'R{r}.2',f'R{r+1}.1',led/4)
        string[f'R{r+1}.2']=led/4
    save('IREF',meet)
    step=q['LED_V_each']/1e5
    for n in range(1,5):
        string[f'K{n}.1']=-(led-step)
        string[f'R{153+n}.1']=-step
        save(f'LED{n}',string)
        string={f'K{n}.2':led-step,f'R{153+n}.2':step}
    string['Q1.3']=-led
    save('LED_RETURN',string)
    pair('SINK_D','Q1.2','Q6.3',led)
    pair('R1_TOP','J7.2','K1.3',src['divider'])
    pair('BIAS_ON','K1.4','R1.1',src['divider'])
    pair('MID_RAW','R1.2','R2.1',src['divider'])
    return result
