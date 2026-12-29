"""List heat outside the three PCBs. Keep omitted and substitute loads explicit."""


def add(s):
    c=s.cards
    d=s.wave['derived']
    n=s.wave['nodes']
    def group(name,keys,note='',mode='wave'):
        losses={k:c[k]['mean_W'] for k in keys.split()}
        p=sum(losses.values())
        assert p>=-1.e-7 and min(losses.values())>-1.e-7,(name,losses)
        s.external(name,max(0.,p),mode,note or 'Sum the listed warm terminal losses.',loss_W=losses)
    for i in range(1,5):
        h=12.6*.15
        a,b=(d[f'V{i}{unit}_apparent_W'] for unit in 'ab')
        s.external('V'+str(i),h+a+b,'equivalent',
           'Two plate estimates plus the rated heater load. The plate branch can include AC signal current.',
            heater_W=h,section_a_W=a,section_b_W=b)
    for i in (5,6):
        p,q=d[f'V{i}_plate_W'],d[f'V{i}_screen_feed_W']
        s.external('V'+str(i),p+q,'equivalent',
           'Plate and screen estimates. Include branch capacitance and sense current error. See the separate 6.3 V load.',
           plate_W=p,screen_feed_W=q)
    group('6.3 V load','Rheater','Both output heaters and any parallel load in one equivalent. Do not add another nominal heater term.','equivalent')
    s.external('12.6 V converter',9.946125-7.9569,'trial',
           'Warm doubler at the 80% converter trial. Four 150 mA loads and the 400 Ω midpoint. Exclude the input leads.',
           input_W=9.946125,output_W=7.9569)
    group('5 V doubler copper','Rfil','Effective series resistor. The extra lead resistance belongs in the separate heater qualification.')
    group('5 V doubler rectifiers','Dplus Dminus Rinbleed')
    s.external('5 V doubler capacitors',d['heater_leakage_W']+c['Resr1']['mean_W']+c['Resr2']['mean_W'],'equivalent',
        'Use constant positive warm leakage and the two ESR terms. Confirm the actual ripple and converter state.',
        leakage_W=d['heater_leakage_W'],rms_A=[c[k]['rms_A'] for k in ('Resr1','Resr2')])
    group('Power transformer','Rprimary Rt Ra Rb Rh',
          'Only the listed primary, tap, high and heater resistances. No core, stray or other supply losses.','equivalent')
    group('Output transformer','RPA RPB RSLOW RSHIGH',
          'Use the assumed transformer. Exclude core and stray loss. No installed winding measurement.','equivalent')
    group('Effects return transformer','Rlowcopper Rhighcopper',
          'Reference circuit only. Use the separate T05 case for hot winding sensitivity. No core loss.','equivalent')
    group('Choke','Rch','DC resistance with the warm RMS current. No magnetic loss.')
    group('Output sockets','R36 R37 R41 R42 R110 R111','Screen and grid resistor equivalents and two cathode sense resistors.','equivalent')
    group('R151','Rsnub','4.7 Ω output network. C151 loss requires installed impedance.')
    group('Tank','RTANK ROUTT','Winding resistance only. No active tank pickup in the quiet return test.')
    group('Audio panel',' '.join('RV'+str(i)+q for i in range(1,10) for q in 'AB'),'Control settings from the warm Clean example.')
    group('Auxiliary audio filters','Requpper Reqlower Rtop Rbottom Rlp1 Rlp2 Reqchip RBLEED',
          'Equivalent external signal conditioner and load. No IC supply current.','equivalent')
    group('Low-voltage output stage','Rbridgep Rbridgen RDRV RPRE RSH8 RWl8a RWl8b',
          'Only the external driver model resistors. Separate the real bridge, driver and leads before using a temperature limit.','equivalent')
    group('Main charge path','Rstart Rclose1 Rstage1 Rclose2 Rctsense','Warm precharge and shunt model. Cold and repeated surges are separate.')
    group('High rail monitors',' '.join(k for k in c if k.startswith(('Rproof','Rmon_'))),'Proof and monitor taps. Exclude active electronics.')
    group('Preamp preload and cutoff','Rpreload Rcuton Rcutdivider Roriginalsense')
    s.external('Preamp series element',d['prior_preamp_pass_W'],'equivalent',
          'Multiply the terminal voltage drop by the synchronized input current. Check the installed control paths and safe operating area.')
    s.external('Screen pass device',n['pass_heat']['mean'],'equivalent',
          'Use the screen model monitor. No installed safe operating area claim.')
    group('Screen control resistors','Rbase_all Remit_all Rdivider Rmonitor Routcap Rdumpoff DsteerA DsteerB',
           'Two equivalents and the listed discrete loads. Exclude drive and control supply loss.','equivalent')
    s.external('Screen monitoring',d['monitor_old_W']+d['monitor_fallback_W'],'equivalent',
        'Both parallel loads appear in the warm fixture. Resolve their physical distribution before assigning temperatures.',
        original_W=d['monitor_old_W'],fallback_W=d['monitor_fallback_W'])
    group('Speaker test load','RLOAD','Power delivered to the separate 8 Ω load. Exclude from heat inside the chassis.','delivered')
    for key,note in [
       ('Cathode limiters','Need limiter voltage and synchronized conduction current. Check both shunts and bypass capacitors.'),
       ('Auxiliary transformers','Need winding resistances, actual cores, enclosure coupling and duty for each unit.'),
       ('Harness and interlocks','Need installed wire lengths, contact resistance, pin sharing and protection device losses.'),
       ('Bias clamp','Need actual shunt currents and component voltages, including power sequencing.'),
       ('C151','Need ESR at operating voltage and ripple spectrum.'),
       ('Control and protection','Need installed panel, monitor, veto and charger losses. The rail load allowance is not device heat.'),
       ('External audio devices','Need driver, limiter and amplifier supply currents and separate switching losses.')]:
        if key=='Cathode limiters' and 'additional_W' in s.wave:
            x=s.wave['additional_W']
            s.external(key,x['a']+x['b'],'wave','Use the synchronized voltage and current of both limiters. Exclude shunts and capacitors.',A_W=x['a'],B_W=x['b'])
        elif key=='Bias clamp' and 'additional_W' in s.wave:
            s.external(key,s.wave['additional_W']['bias'],'wave','Multiply the simultaneous shunt current and bias voltage.')
        else:s.external(key,None,'open',note)
    if 'additional_W' in s.wave:
        s.external('Screen gate control',s.wave['additional_W']['upper'],'wave','Total input power for the modeled gate current.')
