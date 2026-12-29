"""Translate the warm high-voltage model and the auxiliary bank replay to physical positions."""
from math import sqrt
from positions import doc


def rail(s):
    for k in ['D3','D4','D5','D6','D7']:
        s.source(k,style='equivalent',note='Use the rectifier model. Verify the selected forward curve and reverse recovery.')
    for k in ['R17','R38','R39','R40','R503']:
        s.source(k)
    s.source('RV10','Rtrim','equivalent','Use 21 kΩ of the 50 kΩ element. Check the local track rating.')
    for k,card in [('D440','Dhold'),('D441','D440a'),('D442','D440b')]:
        s.source(k,card,'equivalent','BAV199 model only. The proposed BAV21 needs forward drop, leakage and reserve timing checks.')
    for k,card in [('D510','Dcatch'),('D511','Dspare')]:
        s.source(k,card,'equivalent','US1M model only. Check the proposed UF4007 under reverse voltage and catch pulses.')
    s.volts('R440',s.wave['derived']['preamp_grid_body_V'],'Use the stress voltage from the 2.09 MΩ trial with the fitted 2.2 MΩ value.','equivalent')
    s.source('R441','Rbranch')
    # Both paths still total 440 kΩ. Place the bank dissipation at eight physical resistors.
    bank_v=s.cards['RleakcanA']['rms_V']
    for n in [501,502,*range(544,550)]:
        s.volts('R'+str(n),bank_v/4,'Two equal strings. Use a quarter of the bank RMS voltage per resistor.','equivalent')
    old=sum(s.cards[k]['mean_W'] for k in ['R501','R502'])
    assert abs(8*(bank_v/4)**2/220000-old)<1.e-7
    for n in range(520,544):
        arm='R506' if n%4<2 else 'R507'
        s.volts('R'+str(n),s.cards[arm]['rms_V']/2,'Twelve 100 kΩ bodies per arm. Six strings of two in series.','equivalent')
    for n in range(508,516):
        s.volts('R'+str(n),12.6/4,'12.6 V across the 400 Ω midpoint network. Each resistor sees 3.15 V.','bias')
    for k in ['C12','C13','C25','C26','C27','C28','C29','C30','C440']:
        src=s.cards['Chold' if k=='C440' else k]
        film=k in ('C12','C13','C25','C26')
        can=k in ('C29','C30')
        esr=.0068 if film else s.cap_R if can else 1.
        leak=s.cards['Rleakcan'+('A' if k=='C29' else 'B')]['mean_W'] if can else 0.
        i=src['rms_A']
        message=('Trial only. Hold the listed 6.8 mΩ film value constant across the ripple spectrum.' if film else
                 'Equal ideal bank currents. Add model leakage. Use a constant trial impedance for the ripple sensitivity.' if can else
                 'Trial 1 Ω. Exclude leakage. Use the model reserve capacitance of 8 µF for C440.')
        s.put(k,leak+esr*i*i,'trial',message,i,ohm=esr,leakage_W=leak,card_A=i)


def auxiliary(s):
    for k,v in s.bridge['diode'].items():
        s.put(k,v['steady_W'],'supply','Average diode terminal loss over the settled bank interval. Exclude lead loss.',
              v['rms_A'],mean_A=v['mean_A'],start_A=v['peak_zero_phase_A'],curve=s.bridge['model_hash'][:16])
    for k,v in s.bridge['reservoir'].items():
        s.external(k,v['esr_W']+v['leakage_W'],'supply','External auxiliary reservoir. Add ripple and model leakage.',**v)
    choice=doc('jack-budget')['selection']
    for k,watts in s.aux['upper_W'].items():
        a=s.drive['out_A'][k]
        b=s.drive['ground_A'][k]
        s.put(k,watts,'supply','Use the larger Revision B mean or local upper power for this device and load.',
             a,input_ceiling_V=s.aux['upper_V'][k],input_A=a+b,ground_A=b,index=s.index)
        if k in ('U4','U5'):
            pair=(801,802) if k=='U4' else (803,804)
            r=choice['installed_'+k+'_ohm'][1]/2
            for n in pair:s.amp('R'+str(n),a+b,'Use half of the upper installed pair resistance.','supply',r)
    for k,v in [('R240',51.e-6),('R245',51.e-6),('R247',51.e-6)]:
        s.amp(k,v,'Set-current trial at 51 µA.','bias')
    for k,v in [('R241',12.3),('R246',15.4),('R215',5.25)]:
        s.volts(k,v,'Test the upper rail voltage and nominal preload resistance.','bias')
    out=s.drive['out_A']['U5']
    s.amp('R225',out,'Assign the U5 load to the damping and filter path.','supply')
    s.amp('L201',out,'Test the 1.8 mΩ DC resistance at the reference temperature. Exclude core and ripple loss.','trial',.0018)
    s.amp('R242',35.e-6,'Use the data sheet 40 V SHDN high current as a sensitivity. Exclude external clamp current.')
    s.volts('R243',.8,'Use the typical current limit threshold. The monitor current varies with output load.','bias')
    s.put('R244',0.,'inactive','C240 blocks steady DC. Check control transients separately.')
    for k in ('D208','D210','D211','D213'):
        s.put(k,0.,'inactive','Protection diode. Check reverse leakage and rail reversal separately.')


def add(s):
    rail(s)
    auxiliary(s)
