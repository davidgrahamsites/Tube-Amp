"""Package assumptions for the Main B study. No board coordinates or placement."""
from sources import REV

DAT='https://www.yageogroup.com/component-documentation/download/specsheet/'
HHV='https://yageogroup.com/content/datasheet/asset/file/YAGEO-HHV_DATASHEET'
VISHAY='https://www.vishay.com/docs/28907/vr25vr37vr68.pdf'
LIB=REV/'cad/library/Renegade_B.pretty'
# Maximum body dimensions. Screen the incoming pitch at room temperature before insertion.
# type, MPN, group, pitch, body length, width, height, max wire, factory pitch tolerance, trial drill.
FILMS=[
 ('C8 C131','R76PI24704030J','47n',15,18.5,7.7,13.6,.85,.4,1.3),
 ('C120 C121','R76PN32204030J','220n',22.5,26.8,10.2,18.6,.85,.4,1.3),
 ('C140 C141','R76PN34705050J','470n',22.5,26.8,13.2,22.1,.85,.4,1.3),
 ('C9 C15','R76QF0470DQ00J','470p',10,13.2,4.2,9.1,.65,.4,1.1),
 ('C22','R76QD0270DQ00J','270p',7.5,10.2,3.1,8.1,.55,.4,1.0),
 ('C150','C322C220JDG5TA','22p',5.08,5.08,3.81,6.6,.61,.78,1.1),
 ('C151','R76MR42204040J','2.2u',27.5,32.3,18.2,33.1,.85,.4,1.3)]
AXIAL=[
 # MBB specifies a nominal 0.60 mm wire. Limit incoming wires to 0.65 mm.
 ('R31','MBB02070C1003FC100','100k',15.24,6.5,2.5,2.5,.65,None,1.1),
 ('R120 R121 R122 R123 R130 R131 R132 R133 R140 R141 R142 R143','HHV-50FR-52-11M','11M',17.78,9.5,3.6,3.6,.6,None,1.0),
 ('R124 R144','HHV-50FB-52-10M','10M',17.78,9.5,3.6,3.6,.6,None,1.0),
 ('R24 R43','VR37000001005JR500','10M',20.32,9.,4.,4.,.73,None,1.2)]


def label(mpn):
    return ('VR37' if mpn.startswith('VR37') else 'HHV_50' if mpn.startswith('HHV') else mpn)+'_trial'


def select(c):
    for refs,mpn,value,pitch,*_ in FILMS+AXIAL:
        key='Renegade_B:'+label(mpn)
        source='https://www.vishay.com/docs/28766/mbxsma.pdf' if mpn.startswith('MBB') else VISHAY if mpn.startswith('VR37') else HHV if mpn.startswith('HHV') else DAT+mpn
        for ref in refs.split():
            assert c.parts[ref]['value']==value
            c.replace(ref,package=key,why='Trial lead span. Check dimensions and temperature before use.')
            c.parts[ref].update(datasheet=source,fields={'MPN':mpn,'Review':'Screen lead pitch and wire size. No release.'})
            if ref=='R31':c.parts[ref]['fields']['Review']='Screen 99.7 to 100.3 kohm at 25 C. Total window 98.5 to 101.5 kohm. Check temperature.'
    c.replace('R150',package='Renegade_Selected:Yageo_MFR50S_MF0207_P10.16',
              why='Use a 12 kohm series resistor for the presence control.')
    for r,n in [('R150','MFR50SFTE52-12K'),('R909','RT0603BRD075K76L'),('R910','RT0603BRD0718K2L'),
                ('R911','RT0603BRD0720KL'),('RV901','3296W-1-502LF')]:
        c.parts[r].update(fields={'MPN':n,'Review':'Trial only. Check actual fit.'})
    c.parts['R151']['fields']={'Review':'Check a two-wire connection to an external chassis resistor. Hold the wire interface.'}
    assert c.diff()['unassigned']==['C2','J3','J4','JM906','JM907','R151']
