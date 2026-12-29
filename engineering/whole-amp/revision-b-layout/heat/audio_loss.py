"""Model the clean test, the inactive drive channel, tank send and wet-cell bias separately."""
from positions import E,read


def main(s):
    # The whole-amplifier input sets the channel. Keep the other tube bias present.
    for k,v in s.parts.items():
        if v['board']!='main' or not k.startswith('R') or k=='RV901':continue
        if k in s.cards and k!='R909':
            s.source(k)
        elif k in ('R124','R144','R150'):
            s.source(k,{'R124':'Rreturn','R144':'RDTref','R150':'Rstop9'}[k])
        elif 120<=int(k[1:])<=143:
            j=int(k[1:])
            dev=('Rgrade'+str(j-119) if j<124 else ('RG' if j<140 else 'RT')+'abcd'[j%10])
            s.source(k,dev)
        elif k=='R909':
            q=s.cards['Rloop_909']
            for ref,r in [('R909',5760.),('RV901',float(q['value'])-5760.)]:
                s.amp(ref,q['rms_A'],'Split the fitted Rloop_909 leg at 5.76 kΩ.','equivalent',r)
        else:s.source(k,'Rloop_'+k[1:])
    for k in ('R4','R7','R12','R15','R21','R22','R29','R30'):
        assert k in s.lands
    # The supply model budgets 5 mA per audio amplifier. Add port current as a separate heat test.
    opamps(s,'U900',2,['Rloop_907','Rloop_912','Rloop_919','Rloop_952'])
    opamps(s,'U901',1,['Rloop_911','Ccouple'])


def opamps(s,ref,count,keys):
    current=sum(s.cards[k]['rms_A'] for k in keys)
    # Use a simple input-power screen, with no credit for power sent to the load.
    s.put(ref,30*.005*count+15*current,'trial',
          '±15 V. Test 5 mA per amplifier plus 15 V times the sum of the listed output currents. No output credit.',
          .005*count+current,channels=count,extra_rms_A=current,load_cards=keys)


def spring(s):
    for n in (601,602,603,604,605,606,607,608,610,611,612,613,614,615,616,617,618):
        k='R'+str(n)
        s.source(k,style='equivalent',note='Warm rated model with quiet tank and held wet load. No live spring stimulus.')
    for n in (601,602,603,604):
        s.source('D'+str(n),style='equivalent',note='Input or output limiter in the held wet model. No fault.')
    for ref in ('R619','R620'):
        s.volts(ref,15.,'Nominal 15 V rail across 10 kΩ.','bias')
    s.put('RV601',sum(s.cards[k]['mean_W'] for k in ('Rtrimtop','Rtrimbottom')),'equivalent',
          'Sum the losses of the 75 kΩ and 25 kΩ send trim sections.')
    opamps(s,'U10',2,['R605','R604','C602'])
    opamps(s,'U11',2,['R608','C606','R610'])
    opamps(s,'U12',2,['R613','R614','R615','R616'])
    s.put('NT630',None,'copper','Use the three return maps and the continuous copper strip. No separate part heat.')
    wet=read(E/'loss-wet.json')['rows']
    # Hold the command with the largest combined emitter and control current.
    control=max(wet,key=lambda q:q['control_A'])
    s.controller=control
    for k,p in control['loss_W'].items():
        i=control['current_A'].get(k)
        if k in ['R630','R634','RV631']:
            note='DC bias only. No tank signal or high-frequency offset.'
        elif k in ['Q630','Q631']:
            note='Split the mirror loss at the three external terminals. Base current sharing is approximate.'
        else:note='Use the settled 27 °C bias point with the highest control current.'
        s.put(k,p,'bias',note,None if i is None else abs(i),target_V=control['command_V'])
    s.put('U630',.0026*30+control['control_input_W'],'trial',
          'Test 2.6 mA across 30 V. Add control port input power. The parked half and package need confirmation.',
          .0026+control['mirror_A']+control['control_A'],control_W=control['control_input_W'])
    s.put('U631',.005*30,'trial','Bias amplifier allocation. No capacitive switching term.',.005)
    for k in ['R640','R641']:
        s.volts(k,15.,'Test 15 V at an unused buffer pin. Check the installed bias.')
    for k in ['R642','R643','R644']:
        s.put(k,None,'open','Parked half. Verify pin leakage and bias on the selected LM13700.')
    for k in ['R645','R646']:
        s.volts(k,5.,'Independent command-high test. One 47 kΩ pull-down.')
    s.volts('R647',2.5,'Midscale 0 to 5 V pulse test. Assume a settled filter and 2.5 V RMS across R647.')
    s.put('R648',0.,'inactive','Hold a steady command. Exclude the fast charge transient.')
    for k in ('U632','U633'):
        current=5./s.r('R648') if k=='U633' else 5./s.r('R647')
        s.put(k,5.*1.e-7+2.*current**2,'trial',
              'Test 0.1 µA static draw plus a 2 Ω switch at the full 5 V step current through the selected resistor. Exclude switching loss.',
              current,switch_ohm=2.,static_A=1.e-7)


def capacitors(s):
    names={'C120':'CblockA','C121':'CblockB','C8':'C8a','C131':'C8b','C140':'Cdba','C141':'Cdbb','C150':'Cfb'}
    for k,v in s.parts.items():
        if v['board'] not in ('main','reverb') or not k.startswith('C'):continue
        key=names.get(k,k)
        if v['board']=='main' and int(k[1:])>=901:key='Cloop_'+k[1:]
        if key not in s.cards:continue
        item=s.cards[key]
        # Baseline test impedance only. A reactive change in stored energy is not loss.
        esr=.5 if k in ['C1','C5','C7','C10','C14','C603','C606','C607'] else .10
        s.put(k,esr*item['rms_A']**2,'trial','RMS ripple with a trial series resistance. Exclude leakage and dielectric variation.',
              item['rms_A'],ohm=esr,card=key)


def add(s):
    main(s)
    spring(s)
    capacitors(s)
