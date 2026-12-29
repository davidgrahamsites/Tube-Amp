"""Name every terminal and keep the floating pair distinct from its local ground."""
from assemble import stamp,k,mm
from place import OX,OY


def marks(board):
    labels={
        'H1':(5,10.35),'H2':(103,10.35),'H3':(5,53.65),'H4':(103,53.65),
        'J1':(5,21.45),'J2':(71.3,54.4),'J3':(101.5,26.75),'J4':(41.4,4.95),'J5':(41.4,59),
        'U1':(36,26.5),'U2':(61.75,24.8),
        'R1':(37,37.5),'R2':(37,44.4),'R3':(21.4,24),'R4':(20.9,29),
        'R5':(25.9,24),'R6':(25.7,30),'R7':(55.87,34.35),'R8':(60.99,22.7),
        'R9':(52,20.52),'R10':(46.8,15.7),'R11':(55.4,16.44),'R12':(57.09,27.35),
        'R13':(48.1,50.65),'R14':(50.92,46.25),
        'C1':(14,20.5),'C2':(41.82,45.80),'C3':(39.6,23.25),
        'C4':(26.8,21),'C5':(33.4,23.45),'C6':(33.4,25.6),
        'C7':(26.4,35.4),'C8':(26.4,37.9),'C9':(26.4,40.1),'C10':(45.7,22.55),'C11':(50.4,43.5),
        'C12':(54.00,27.28),'C13':(74.54,31.625),'C14':(74.54,35.625),'C15':(74.36,26.95),'C16':(74.36,29.325),
        'C17':(91.1,24.2),'C18':(91.1,43.05),'C19':(74.62,37.83),'C20':(74.62,41.17),
        'C21':(76.65,55.6),'C22':(64.7,25.63),'C23':(64.25,21.95),'C24':(73.75,9.24),
        'C25':(61.68,39.60),'C26':(60.5,42.35),'L1':(81.4,20.84),'L2':(81.4,46.47),
        'TP1':(36,42.0),'TP2':(40,17.75),'TP3':(13,33.78),
        'TP4':(46.42,19),'TP5':(60.5,16.1),'TP6':(61.2,44.5)}
    def setup(t,x,y,h,back=False):
        t.SetLayer(k.B_SilkS if back else k.F_SilkS)
        t.SetMirrored(back)
        t.SetTextSize(mm((h,h)))
        t.SetTextThickness(k.FromMM(max(.135,round(.16*h,3))))
        t.SetTextAngleDegrees(0)
        t.SetPosition(mm((OX+x,OY+y)))
        t.SetVisible(True)
    for fp in board.GetFootprints():
        r=fp.GetReference()
        setup(fp.Reference(),*labels.pop(r),1.04 if r[0]in 'JUL' else .81)
        if r in ('C19','C20'):fp.Reference().SetTextAngleDegrees(90)
        if r in ('C15','C16'):
            fp.Reference().SetTextSize(mm((.80,.80)))
            fp.Reference().SetTextThickness(k.FromMM(.125))
    assert not labels
    marks=[('RENEGADE',22,6,2.15),('T05-A   /   FX RETURN',22,10.4,1.22),
           ('ENGINEERING SAMPLE',22,54,1.25),('HOLD   /   NO POWER',22,57.5,1.1),
           ('SIGNAL',5,23.64,.90),('GND',5,32.85,.9),
           ('ENABLE',49.25,9.6,1.04),('+15',47,2.35,.87),('SD',51.5,2.35,.87),
           ('PLAY',49.25,54.95,1.04),('GND',47,61.65,.87),('CMD',51.5,61.65,.87),
           ('+15 V',69,61.62,.87),('GND',73.8,61.62,.87),('DC',71.3,56.44,.85),
           ('LO +',101.5,28.94,.88),('LO -',101.5,38.27,.88),
           ('FLOATING',93.12,33.62,1.0),('NO GND',101.5,40.71,.9),
           ('MID',34.12,38.25,.81),('FILTER',40,15.87,.83),('GND',13,38.24,.81),
           ('FAULT',45.65,17.52,.83),('SD',63.3,16.1,.83),('MUTE',61.2,46.32,.82),
           ('ISOLATED 15 V ONLY',85,60,1.1)]
    back=[('T05-A  /  RENEGADE',25,8,1.52),('LOW WINDING ONLY',89,16,1.05),
          ('SIGNAL',5,23.5,.91),('GND',5,33,.91),('LO +',101.5,28.8,.95),('LO -',101.5,38.4,.95),
          ('+15 V',69,61.6,.87),('GND',73.8,61.6,.87),('ENABLE',49.25,8.66,1.08),
          ('+15',47,2.4,.87),('SD',51.5,2.4,.87),('PLAY',49.25,55.34,1.08),
          ('GND',47,61.6,.87),('CMD',51.5,61.6,.87)]
    for face,items in enumerate((marks,back)):
        for i,(s,x,y,h) in enumerate(items):
            t=k.PCB_TEXT(board)
            t.SetText(s)
            setup(t,x,y,h,bool(face))
            t.SetUuid(stamp('T05-A/text/%d/%d'%(face,i)))
            board.Add(t)
