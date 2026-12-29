"""Switch logic, delay, detection and reset sheets. Draw complete cases with power pins."""
def request(d):
    for i,(r,key,label) in enumerate([('J4','E','ENABLE'),('JM','M','MATCH'),('J5','P','PLAY')]):
        y=54+46*i
        d.legend(19,y-19,'0'+str(i+1)+'    '+label)
        d.terminal(r,33,y)
        d.string('RF'+key,105,y)
        d.parallel('RD'+key+' CF'+key,189,y)
    d.note(19,183,'J4, J6 and J5 are the board ends of the three external contacts. The three controls have no off-board power source.')
    d.note(19,191,'J5 pad 1 is Pwire. Pad 2 is P_SEND. Keep J7 separate.')

def compare(d):
    d.legend(18,35,'01    Convert the command and fault levels')
    d.block('U11',59,81)
    d.string('CX11',58,129)
    d.legend(128,35,'02    Set the SDZ and PLAY thresholds')
    d.string('RV11',158,57)
    d.parallel('RV11A RV11B',231,57)
    d.string('RZ11',291,57)
    d.string('RH11SA RH11SB RZ11S',159,95,27)
    d.parallel('CS11A CS11B',258,95)
    d.string('RH11PA RH11PB RZ11P',159,125,27)
    d.string('RH11F RZ11F',158,151,27)
    d.note(18,181,'The reference branch at REF_A uses the parallel pair. Keep the two filter capacitors at SD_S.')
    d.note(18,190,'U11 drives the bridge through separate dividers. Its feedback outputs go to Q9 and Q10.')

def fault(d):
    d.legend(18,34,'01    Watch RUN independently of FAULTZ')
    d.string('RH11TA RH11TB RH11TC RH11TD RZ11T',40,54,24)
    d.parallel('RH11X RH11Y',208,54)
    d.string('RZ11X',276,54)
    for i,r in enumerate(('9','10')):
        y=107+50*i
        d.legend(18,y-19,'0'+str(i+2)+'    '+('Bridge fault' if i==0 else 'Monitor fault'))
        d.string('RQ'+r,47,y)
        d.transistor('Q'+r,136,y)
        d.string('RPQ'+r+'A RPQ'+r+'B',219,y,25)
    d.note(18,193,'A missing GOOD signal releases the pull-up. The powered fault delay is independent of the optocoupler drive.')

def logic(d,groups):
    for i,(n,title)in enumerate(groups):
        x=55+101*(i%3)
        y=68+79*(i//3)
        d.legend(x-34,y-33,'0'+str(i+1)+'    '+title)
        d.block('U'+str(n),x,y)
        d.string('CX'+str(n),x,y+27)
def enable(d):
    logic(d,[(17,'Condition the three inputs'),(18,'Combine the reset states'),(19,'Form EN and OFF'),
             (20,'Permit the next stage'),(21,'Select the LED paths'),(22,'Release PLAY and the clamp')])
    d.note(20,193,'R0 through R3 are logic signals. Find the matching reset outputs on the next sheet.')
def delays(d):
    for i in range(4):
        n=str(13+i)
        x=54+148*(i%2)
        y=55+83*(i//2)
        d.legend(x-35,y-21,'0'+str(i+1)+'    Reset signal R'+str(i))
        d.block('U'+n,x,y)
        d.group('CX'+n+' RP'+n,x+66,y-5,14)
        if i<2:d.string(' '.join('RT'+n+c for c in 'ABC'),x,y+29,22)
    d.note(19,186,'U13 and U14 use their CT strings to V3. U15 and U16 have CT open. Do not bypass the delay pins.')
def stop(d):
    logic(d,[(26,'Generate reset and SDZ command'),(27,'Combine both fault inputs'),(28,'Control the hold interval')])
    d.legend(20,116,'04    Filter the release of EN')
    d.string('RF23 CF23',49,144,27)
    d.note(20,177,'An undervoltage can remove RUN before the digital timer expires. Keep the independent series switch in the LED return.')
    d.note(20,185,'Trace the feedback through S, T1 and DONE before allowing a restart.')
def hold(d):
    for i,(n,desc)in enumerate([('23','Permit SDZ'),('24','Delay T1'),('25','Delay DONE')]):
        y=55+49*i
        d.legend(18,y-20,'0'+str(i+1)+'    '+desc)
        d.block('U'+n,58,y)
        d.string('RP'+n,141,y)
        d.string('CX'+n,211,y)
        if i>0:d.string('CT'+n,280,y)
    d.note(18,188,'S holds the command during a powered fault. CT is open at U23. Each delay has its own capacitor and pull-up.')
