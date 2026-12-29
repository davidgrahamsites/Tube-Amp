"""Cross-check both EL34 circuits beyond the board contact. No approval of tube type or wiring."""
ENDS=(('V5','A','JM033.1',2,'R33','R36','R41','R110'),
      ('V6','B','JM034.1',4,'R34','R37','R42','R111'))


def targets(src,nets,contacts):
    uses={(r['owner'],r['ref']):r for r in src.read('one-uses.csv')}
    hold={q['group']:q for q in src.read('one-unresolved.csv')}
    assert hold['Cathode protection']['count']=='2'
    assert hold['Output pair']['count']=='2' and 'Screen and preamp' in hold
    assert set(nets['main','BIAS_OUT'])=={'JM002.1','R33.2','R34.2'}
    assert contacts['M-grid',1]['Drawing contact']=='JM002.1'
    assert contacts['P-bias',3]['Drawing contact']=='JP002.1'
    assert contacts['M-grid',3]['Net']=='-'
    for tube,leg,pad,slot,ret,grid,screen,shunt in ENDS:
        lead=contacts['M-grid',slot]
        assert lead['Drawing contact']==pad and lead['Net']=='GRID_'+leg+'_FEED'
        assert {pad,ret+'.1'}<=set(nets['main',lead['Net']])
        assert lead['Far end']==f'{grid} input. {grid} output goes to {tube} pin 5.'
        stop=uses['Output sockets',grid]
        assert stop['mpn']=='MFR50SFTE52-1K5' and stop['count']=='1' and tube+' pin 5' in stop['use']
        assert uses['Main',ret]['mpn']=='MF0207FTE52-220K'
        assert uses['Sockets',tube]['mpn']=='VTB8-ST'
        assert shunt in hold['Cathode protection']['action']
        assert screen in ('R41','R42')
        checks=[
            ('Suppressor | K_'+leg,'Confirm the actual tube pinout. Verify the local link to pin 8 and no chassis bypass.'),
            ('Heater | end 1','Match the heater pair to the output winding. Check both legs independently of the cathode.'),
            ('Plate | OT_P'+leg,'Record the correct primary end and phase. Keep the unused striped taps insulated separately.'),
            ('Screen | '+screen,'Trace the individual feed and steering diode. Confirm the accepted cold interval, insulation and heat sink.'),
            (f'Grid | {pad} through {grid} to pin 5',f'Check M-grid slot {slot} and {ret}. Check continuity through the socket contact and the bias return. A reading at JP027 cannot verify this contact.'),
            ('Unassigned | no tie point','Check the exact tube data. Keep this position free of other conductors.'),
            ('Heater | end 2','Check the other heater terminal. Record orientation and the return path.'),
            ('Cathode | K_'+leg,f'Trace the limiter, local capacitor and release resistor to the top of {shunt}. Check both ends before installing the tube.')]
        for ix,(name,check) in enumerate(checks,1):
            yield ('Socket pin',tube+'.'+str(ix),name,check,'../harness.html#select')
        yield ('Shunt',shunt,'SENSE_'+leg+' to common | 1 ohm model',
               'Check both sense connections and the independent trip path. Verify voltage drop, total error and no parallel ground return.',
               'one-unresolved.csv')
