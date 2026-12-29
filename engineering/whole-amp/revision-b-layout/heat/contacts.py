"""Load the connector contacts. Model a sensitivity at each known pole with one series joint."""
from positions import geometry


def add(s):
    c=s.cards
    d=s.drive
    u=d['out_A']
    def amps(k):return c[k]['rms_A']
    def land(k,terms,note):
        v=list(terms)
        assert 0<len(v)<=len({n for n,net,*_ in info[k]['pads'] if net}),k
        power=sum(x*x for x in v)*s.jack_R
        s.put(k,power,'trial',note+' Use one contact resistance per listed pole. Omit cable loss.',
              max(v),pole_A=v,ohm_per_pole=s.jack_R)
    info={k:geometry(v['board'])[k] for k,v in s.parts.items() if k.startswith('J')}
    # These are combined load cases. Branch and return currents do not assume cancellation.
    for n,plate,cathode,grid,tail in [(1,'R4','R3','R7','R8'),(2,'R12','R11','R15','R16')]:
        land(f'J100{n}',[amps(k) for k in [plate,cathode,grid,tail]],'Two preamp stages. Count the plate and cathode poles.')
    land('J1003',[amps(k) for k in ['R21','R20','R22','R22']],'Drive stage and follower. Use R22 for the follower plate and cathode.')
    land('J1004',[amps(k) for k in ['R29','R26','R30']],'Phase inverter. Omit grid currents.')
    relay=s.lands['K3']['A']
    land('J1005',[2*relay]*2,'K1 and K2. Supply and return.')
    land('J1006',[amps('R33')+amps('R34'),amps('R36'),amps('R37')],'Grid feeds. Sum the two RMS bias currents for their shared contact.')
    early=sum(amps(k) for k in ('R4','R7','R12','R15'))
    late=sum(amps(k) for k in ('R21','R22','R29','R30'))
    for k in ('J1007','J1105'):
        land(k,[early,late],'Sum the plate resistor currents at each rail. Exclude signal coupling and capacitor leakage.')
    land('J1010',[amps('R31')]*2,'Feedback sample only. The load and snubber remain off board.')
    land('JM906',[amps('Rlowcopper')]*2,'Effects transformer low winding and return.')
    land('JM907',[amps('Rhighcopper')]*2,'Effects transformer high winding and return.')
    # Use the local audio IC allowances even if larger than the lower idle supply table.
    main=sum(s.lands[k]['A'] for k in ('U900','U901'))
    wet=sum(s.lands[k]['A'] for k in ('U10','U11','U12','U630','U631','R619','R620','R640','R641'))
    land('JM903',[main,2*main,main],'Main audio allowances on both rails. Sum both for the return.')
    land('JR6',[wet,2*wet,wet,relay,relay],'Reverb rail allowances plus the relay. Sum both audio rails for the return.')
    land('JR2',[amps('RTANK')]*2,'Tank send winding and return.')
    land('J1101',[3*relay,2*relay,relay],'Three relay coils and two returns.')
    land('J1102',[u['U6'],u['U6']+u['U7'],u['U7']],'Apply all audio regulator outputs to this connector. Sum both for the return.')
    land('J1104',[amps('D7'),amps('R33')+amps('R34')],'Rectifier and grid bias feed. Exclude control loads on bias.')
    full=s.wave['nodes']['cb506_rect']['rms']
    land('J1106',[full,full,amps('Rch')],'Rectifier. Count both sides of the charge stage and the choke output.')
    land('J1107',[amps('Rctsense')],'Return via the center tap sense element. Exclude other returns.')
    land('J1108',[12.6/400]*2,'Midpoint network only. The tube heater current uses separate wires.')
    land('J1109',[amps('D3'),amps('D5')],'Two poles. One joint per pole. Lead sharing remains open.')
    stage=s.wave['nodes']['cb506_stage']['rms']
    land('J1110',[stage]*2,'Preamp regulator series current at both poles.')
    screen=sum(amps(k) for k in ('R41','R42','Rdivider'))
    land('J1111',[screen,screen,amps('Rmonitor')],'Screen stage series current estimate. Exclude monitor and pass control feeds from this estimate.')
    land('J1112',[0.,0.],'R234 idle. Check a sustained trip separately.')
    bus=s.bridge['bus']
    land('JC021',[d['raw_A']['IP']]+[bus[k]['rms_A'] for k in ('CTRL_AC2','BRIDGE_POS','CTRL_AC1','BRIDGE_NEG')],
         'Use true RMS for each bridge pole. Charge and DC load use separate contacts. Assign the full positive raw load.')
    inv=d['raw_A']['IN']
    land('JC022',[inv,inv],'Use the negative raw load on both poles. Other ground currents need the harness.')
    hi=u['U4']+d['ground_A']['U4']
    land('JC032',[hi],'Positive cut switch feed. Exclude auxiliary control current.')
    land('JC033',[hi],'Positive cut switch output. Exclude enable current.')

    # Sum RMS magnitudes at a wiper. This gives an upper comparison without assuming phase.
    land('J1008',[amps('R1')]*2,'Input and return. Exclude cable capacitance upstream of R1.')
    land('J1009',[early+late+2*main],'Return sharing trial. Assign the plate and local audio allowance to this reference alone. Exclude loop currents.')
    for n in range(1,10):
        x,y=[amps('RV'+str(n)+suffix) for suffix in 'AB']
        if n==9:terms=[x,amps('Rstop9'),y]
        else:terms=[x,x+y,y]
        land('J'+str(1010+n),terms,'Panel control. Sum the two branch magnitudes at the wiper. Count strapped positions separately.')
    for k in ('JM036','JR5'):
        peak=sum(amps(j) for j in ('R24','C19'))
        land(k,[peak]*2,'Mixer output. Sum R24 and C19. Assign the same current to the return.')
    for k in ('JM901','JR1'):
        peak=sum(amps(j) for j in ('R612','C601'))
        land(k,[peak]*2,'Effects return. Sum the dry and tank send inputs. Include a return pole.')
    send=amps('Rsend_load')+amps('Csend_load')
    tip=amps('Rjack_normal')
    land('JM902',[send,send,tip,tip,tip],'Normal jack. Include send, normal contact and tip. Exclude inserted equipment.')
    land('JR3',[amps('C604')]*2,'Held pickup model only. Check the real tank signal independently.')
    pwm=5./s.r('R645')
    enable=5./s.r('R646')
    vref=5./s.r('R647')+2.e-7
    land('JR7',[vref,pwm+enable+vref,pwm,enable],'Command trial. Count two high inputs and a 5 V step through R647. Exclude the short R648 charging pulse.')
    # Each held contact is a separate heat check. Do not use the sum as a power supply specification.
    land('J1103',[5.25/s.r('R322')]*2,'Held reset. Test the R322 pull-up.')
    for first,n in [('JC023',301),('JC025',311)]:
        land(first,[s.lands['R'+str(n)]['A']]*2,'Closed remote switch. Use the series resistor and pull-up.')
        land('JC0'+str(int(first[-2:])+1),[5.25/s.r('R'+str(n+1))]*2,'Closed local switch. Use the pull-up alone.')
    permit=sum(s.lands[k]['A'] for k in ('R325','R326'))
    land('JC031',[permit]*2,'Relay permit pair. Exclude gate leakage.')
    land('JC034',[s.lands['R242']['A']],'Regulator enable pin trial. The external detector draw and clamp current remain open.')
    for j,k in zip(('JP024','JP025'),('a','b'),strict=True):
        land(j,[amps('Rmon_'+k+'_'+v) for v in ('b_main','b_screen','screen_limited','screen_mon','b_pre','b_early')],
             'Discharge sensing taps only. Use the high rail model. Exclude all switching and bleeder current.')
    land('JP026',[amps('D440b')]*2,'Start bias. Use the warm isolation diode current. Exclude startup.')
    land('JP027',[amps('Rproofup'),amps('Rproofgrid'),amps('Rproofcap')+amps('Rproofopen')],
         'Proof inputs. Use the three sense branches. Exclude forced proof pulses.')
