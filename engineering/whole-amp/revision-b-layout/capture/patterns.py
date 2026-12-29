"""Select drawing-specific trial footprints. Keep device order explicit."""
import re
from swap import POWER
from paths import CUSTOM,TRIAL,footprint
from land import write,pair,pin,tail

def trial(name):
    return CUSTOM+':'+name


ASSIGN={'main':{'C2':trial('PSA251_18'),'C15':trial('R76QF_12'),'C22':trial('R76QD_12'),
                 'C150':trial('C322_12'),'U901':'Renegade_Selected:TE_1-2199298-2_DIP8_Socket'},
        'power':{**POWER,'U210':trial('RHF0024A'),'RV10':trial('Trim_503_guard'),'C220':trial('MKS2_1u'),'C221':trial('MKS2_1u'),'C321':trial('KNSCHA_82CL0125'),
                 'C222':'Capacitor_SMD:CP_Elec_6.3x5.8',
                 'C27':trial('NFA200_P7'),'C28':trial('NFA200_P7'),'C440':trial('NFA200_P7'),
                 'R17':trial('PAC5_P32'),'R40':trial('EP10_P44'),'R440':'Renegade_B:VR37_trial',
                 'R801':trial('AC03_P22'),'R802':trial('AC03_P22'),
                 'R803':trial('SQP10_P42'),'R804':trial('SQP10_P42'),
                 'U3':trial('DSE0006A'),'L201':trial('XGL6060'),
                 'U4':trial('LT3086_T7_review'),'U6':trial('LT3086_T7_review')},
        'reverb':{'U631':'Renegade_Selected:TE_1-2199298-2_DIP8_Socket'}}


def passive():
    # Mechanical reserves, including bends and local thermal space. Verify each lot.
    pair('PSA251_18','PSA251F630V',18,(12,7),1,2,axial=True)
    pair('R76QF_12','R76QF0470DQ00J formed leads',12,(13.5,4.5),1,2)
    pair('R76QD_12','R76QD0270DQ00J formed leads',12,(10.5,3.4),1,2)
    pair('C322_12','C322C220JDG5TA formed leads',12,(7.5,4.1),1,2)
    pair('MKS2_1u','WIMA MKS2B041001C00JI00',5,(7.5,4),.9,1.6)
    pair('KNSCHA_82CL0125','KNSCHA 82CL0125',5,(8,5),.9,1.65)
    pair('NFA200_P7','NFA200VB10M8 formed lead trial',7,(8.5,8.5),1,2,polar=True)
    pair('PAC5_P32','PAC500001002FAC000',32,(25,9),1.3,2.4,axial=True,room=1.25)
    pair('EP10_P44','EP10WSS1K0JBB',44,(37,11),1.4,2.6,axial=True,room=1.25)
    pair('AC03_P22','AC03000003008JAC00',22,(15,6.5),1.2,2.2,axial=True,room=1.25)
    pair('SQP10_P42','SQP10AJB-8R2',42,(36,11),1.3,2.5,axial=True,room=1.5)
    write('UF4007_P15','Vishay UF4007-E3/54 DO-41. Verify bend space and surge capability',
          (4.92,-1.45,10.32,1.45),(-1.68,-2,16.92,2),
          [pin(1,0,0,2.3,2.3,1.25),pin(2,15.24,0,2.3,2.3,1.25)],dot=(4.92,0))
    # Maintain the wiper short. Use insulated, supported extended leads pending a physical fit trial.
    write('Trim_503_guard','Bourns 3296W-1-503LF bracket trial. Check extensions and adjustment access',
           (-9.5,-2.6,.9,2.6),(-10.2,-3.35,1.3,3.35),
           [pin(1,0,0,1.55,1.55,.9),pin(2,-6.35,0,1.55,1.55,.9),pin(3,-8.89,0,1.55,1.55,.9)])
    # Coilcraft document 1621-1. Mark the short start at pad one.
    write('XGL6060','Coilcraft XGL6060 1.43 by 5.50 mm lands on 4.04 mm centers',
          (-3.255,-3.355,3.255,3.355),(-3.85,-3.95,3.85,3.95),
          [pin(1,-2.02,0,1.43,5.5),pin(2,2.02,0,1.43,5.5)],dot=(-2.02,-3.27))


def chips():
    # TI RHF0024A 4219064/A. One solder land and six paste windows on the exposed return.
    ring=[pin(i+1,-1.9,-1.5+.5*i,.6,.24) for i in range(7)]
    ring.extend(pin(i+8,-1+.5*i,2.4,.24,.6) for i in range(5))
    ring.extend(pin(i+13,1.9,1.5-.5*i,.6,.24) for i in range(7))
    ring.extend(pin(i+20,1-.5*i,-2.4,.24,.6) for i in range(5))
    ring.append('(pad "25" smd rect (at 0 0) (size 2.65 3.65) (layers "F.Cu" "F.Mask"))')
    for x in (-.685,.685):
        for y in (-1.24,0,1.24):
            ring.append(f'(pad "" smd rect (at {x} {y}) (size 1.04 1.17) (layers "F.Paste"))')
    # Keep the solder land at the TI size. Bring the short fanouts through the mask.
    # Join RTN to the exposed return directly. Never join exposed metal to GND.
    ring.extend([tail(10,0,2.845,.24,.51),tail(15,1.46,.5,.5,.24)])
    for n,y in ((14,1.),(15,.5),(17,-.5)):
        ring.append(tail(n,2.375,y,.55,.24))
    write('RHF0024A','TPS26601RHFR TI 4219064 A. Check thermal paths to BRK_RTN',
          (-2,-2.5,2,2.5),(-2.675,-3.175,2.675,3.175),ring,dot=(-2.05,-2.37))
    # TI DSE0006A. 4220552/B. Verify mask and stencil against TI before release.
    write('DSE0006A','TPS389001DSER WSON-6 bottom lands seen from the board top',
          (-.75,-.75,.75,.75),(-1.4,-1.3,1.4,1.3),
          [pin(1,-.55,-.5,.8,.25),pin(2,-.6,0,.7,.25),pin(3,-.6,.5,.7,.25),
           pin(4,.6,.5,.7,.25),pin(5,.6,0,.7,.25),pin(6,.6,-.5,.7,.25),
           tail(2,-1.095,0,.51,.24),tail(5,1.095,0,.51,.24)],dot=(-.65,-1.04))
    # ADI 05-08-1422. Verify odd and even row direction, tab offset and actual lead form.
    write('LT3086_T7_review','LT3086 IT7 staged row trial. Grounded tab faces rear',
          (-1.5,-4.7,9.12,.6),(-2.15,-5.45,9.8,6.1),
          [pin(i+1,round(i*1.27,2),0 if i%2==0 else 4.445,2.0,2.25,1.35) for i in range(7)],
          dot=(-1.43,1.52))


def ph():
    # Keep JST contact and latch positions. Add 0.10 mm per side at the narrow axis.
    for count in [2,4]:
        origin=f'Connector_JST:JST_PH_B{count}B-PH-K_1x{count:02d}_P2.00mm_Vertical'
        old=footprint(origin).read_text()
        assert old.count('(drill 0.75)')==count
        new,n=re.subn(r'\(size 1\.2 (1\.[0-9]+)\)',r'(size 1.4 \1)',old)
        assert n==count,(count,n)
        new=new.replace(origin.split(':')[1]+'"',f'PH{count}_ring"',1)
        (TRIAL/f'PH{count}_ring.kicad_mod').write_text(new)


def hv():
    # Guarded connector envelope for placement. Pin row geometry requires confirmation.
    pads=[pin(i+1,10.16*i,y,3.5,3.5,2.3,rad=y!=0) for i in range(2) for y in (0,5,10,15)]
    write('PC16_1716846_trial','Phoenix Contact 1716846 four holes per pole. Trial row spacing',
           (-5.7,-9,15.86,23.9),(-6.7,-10,16.86,24.9),pads)


def make():
    TRIAL.mkdir(exist_ok=True,parents=True)
    passive()
    chips()
    ph()
    hv()
