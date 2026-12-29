"""PowerControl high voltage, bias and elevated heater connections. Exclude external protection internals."""
from pc_base import R,CP,FILM,S23,DPAIR,boundary


def high(c):
    for ref in ['C29','C30']:
        c.replace(ref,value='56u 600V',pins={1:'B_RAW',2:'GND'},why='Both cans see the full rail. Verify snap-in and relief clearances.')
    # Keep each end on its own capacitor. A shared intermediate node would backfeed an isolated can.
    for label,refs in (('A',('R501','R544','R545','R502')),('B',('R546','R547','R548','R549'))):
        points=['B_RAW']+['BLEED_'+label+str(k) for k in (1,2,3)]+['GND']
        note='Use the '+label+' discharge path only. Terminate both leads at '+('C29' if label=='A' else 'C30')+'.'
        for ref,a,b in zip(refs,points[:-1],points[1:],strict=True):
            if ref in ('R501','R502'):
                c.replace(ref,pins={1:a,2:b},why=note)
            else:
                c.add(ref,'220k',R,a+' '+b,note,c.parts['R501']['footprint'])
    for ref in ['D510','D511']:
        c.add(ref,'US1M','Device:D','B_RAW B_SCREEN','Provide a second return path for choke current. Verify independent terminations.','Diode_SMD:D_SMA')
    c.replace('R17',value='10k 5W',package='',why='Provide independent support. The original hole span is too short.')
    # Keep the controlled feed out of the branch from JP007 to the screen limiter.
    boundary(c,'JP020','Series input','B_SCREEN')
    boundary(c,'JP021','Series return','B_PRE')
    boundary(c,'JP022','Screen input','B_SCREEN')
    # The two rails below remain inside the separate screen protection assembly.
    # Do not invent a connection between a measurement point and an output tube.
    boundary(c,'JP023','Screen sense','SCREEN_LIMITED SCREEN_MON')
    for r in ('JP024','JP025'):
        boundary(c,r,'Discharge pickups','B_RAW B_SCREEN SCREEN_LIMITED SCREEN_MON B_PRE B_EARLY')
    # No shared pickup or sense plug. The sense common is part of the external instrument circuit.
    for n in range(4):
        ref='C'+str([12,13,25,26][n])
        c.replace(ref,value='50u 600V',why='Show the rating of the nonpolar film bank.')


def bias(c):
    c.replace('R40',value='1k 10W',package='',why='Use a separate supported resistor. Verify pulse energy.')
    c.replace('R38',pins={2:'BIAS_ADJ'},why='Keep the tap distinct from the protected grid bus.')
    c.replace('RV10',pins={1:'BIAS_ADJ'},value='50k',why='Keep the wiper tied to pin 3. Set the actual negative supply under controlled conditions.')
    for n,a,b in [(440,'BIAS_OUT','BIAS_ADJ'),(441,'BIAS_OUT','BIAS_DUAL'),(442,'BIAS_DUAL','BIAS_START')]:
        c.add('D'+str(n),'BAV199',DPAIR,f'{a} {b} {b}',
              'Use one junction per separate package. Short the unused half from pin 3 to pin 2.',S23)
    c.add('R440','2.2M',R,'BIAS_OUT GND','Retain the grid return under reserve power.')
    c.add('R441','100k',R,'BIAS_OUT BIAS_STORE','Limit discharge into a shorted storage capacitor.',FILM)
    c.add('C440','10u',CP,'GND BIAS_STORE','Provide 8 uF minimum for reserve trials. Verify leakage and pulse current.')
    boundary(c,'JP026','Start bias','BIAS_START GND')
    boundary(c,'JP027','Bias pickups','BIAS_ADJ BIAS_OUT BIAS_STORE')


def heater(c):
    for i in range(6):
        for j,(a,b) in enumerate([('B_PRE','HREF'),('HREF','GND')]):
            mid='HTR_'+('UP_' if j==0 else 'LOW_')+str(i+1)
            for k,nets in enumerate((f'{a} {mid}',f'{mid} {b}')):
                c.add('R'+str(520+i*4+j*2+k),'100k',R,nets,
                      'Use six independent series pairs per arm. Leave out the old capacitor.',FILM)
    for n in (9,10):
        net='PRE_HEAT_'+('A' if n==9 else 'B')
        c.replace('JP0'+str(n).zfill(2),value=net,pins={1:net},why='Use the preamp winding only.')
        for j in range(2):
            leg=n-9
            start=508+leg+4*j
            mid='MID_'+('A' if n==9 else 'B')+str(j+1)
            why='Supply 31.5 mA at 12.6 V across the full midpoint network. Keep one string after a single open.'
            r='R'+str(start)
            if j==0:
                c.replace(r,value='200',pins={1:net,2:mid},why=why)
            else:
                c.add(r,'200',R,f'{net} {mid}',why,FILM)
            c.add('R'+str(start+2),'200',R,f'{mid} HREF',why,FILM)
