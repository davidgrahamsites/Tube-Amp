"""Loose housing sizes. The mated dimension is a separate input to clearance screening."""
from collections import defaultdict
from pathlib import Path
import csv

def schedule(d):
    source=Path(__file__).resolve().parents[2]/'build-review/evidence/contacts.csv'
    rows=list(csv.DictReader(source.open()))
    refs=defaultdict(set)
    for r in rows:
        refs[r['mate']].add(r['header'])
        refs[r['terminal']].add(r['header'])
    refs['PHR-3'].add('J902')
    refs['SPH-002T-P0.5S'].add('J902')
    ours=[]
    def places(m):
        assert refs[m],m
        return ' '.join(sorted(refs[m]))
    def plug(code,name,role,style,doc,dim,count,pitch,z,bore,**opts):
        other=dict(page=2 if style=='jstplug'else 1,basis='Drawing outline')|opts
        note=other.pop('detail','')
        note+=(' Use '+str(z)+' mm as the seated projection in this trial.'if z else ' Hold the seated projection.')
        if code.startswith('XH'):note+=' The contact end uses width B and 4.10 mm depth. Model the row 0.575 mm off center. Verify this offset and the locking tabs.'
        if code.startswith('PH'):note+=' The model uses a stepped nose and assumes a 0.55 mm offset to the pin row. Check the conflict with the floor of the header model.'
        if code=='EH2':note+=' The model assumes a 0.40 mm offset to the pin row. Check the shoulder and floor of the header.'
        if code=='VH2':note+=' The model uses the 5.70 mm body and 10.50 mm latch envelope. Confirm the assumed 1.50 mm pin offset and check the cutouts.'
        if code=='MF4':note+=' Model separate entry towers and an approximate latch. Confirm terminal orientation against the drawing.'
        if code.startswith(('GM','MS')):note+=' The stepped 3.76 mm crown is a trial profile. Confirm it against a sample before relying on the fit.'
        if code=='MS5':note+=' Check the current 18.30 mm length against the earlier 18.20 mm drawing. The 8.40 mm nose is an assumption.'
        note+=' Check the cable exit and release path. The cavities and latch surfaces are illustrative.'
        ours.append(d(code,places(name),name,role,style,doc,dim,note.strip(),datum='Nose of plug',mpn=name,
                      circuits=count,pitch=pitch,seated=z,bore=bore,**other))
    # The XH sheet shows body width B and the larger C across the ears.
    for n in (2,3,5):
        plug(f'XH{n}',f'XHP-{n}','JST XH','jstplug','XHP-3',[round(4.8+2.5*(n-1),2),5.7,7.75],n,2.5,9.8,1.96)
    for n in (2,3,4):
        plug(f'PH{n}',f'PHR-{n}','JST PH','jstplug','PHR-3',[round(3.8+2*(n-1),2),4.5,6.85],n,2,9.6 if n==3 else 8.,1.54,
             detail='Include the 0.5 mm rim. Measure J902 along the side entry axis from the back of the header.'if n==3 else'Include the 0.5 mm rim.')
    plug('EH2','EHR-2','JST EH','jstplug','EHR-2',[7,3.8,7.1],2,2.5,8.1,1.78,detail='Include the 0.6 mm lip.')
    plug('VH2','VHR-2N','JST VH','jstplug','VHR-2N',[7.86,10.5,13.3],2,3.96,16.5,3.05,detail='Use the N body. Do not substitute a retainer version in the space check.')
    plug('KK5','22012057','Molex KK 254','jstplug','kk',[13.26,6.73,12.7],5,2.54,None,1.8,page=1,detail='Check the lock ramp and mating direction at JR6.')
    plug('MF4','430250400','Molex Micro-Fit 3.0','micro','micro',[6.85,10.81,14.0],4,3,17.56,2.3,
         detail='This is a two-row housing. Use the 17.64 mm catalog value for the upper check. The reference uses eight similar control plugs. P1 removes these eight positions.')
    for n,part in enumerate(['1766990','1767012','1767025','1767038','1767041'],2):
        plug('GM'+str(n),part,'Phoenix Contact GMSTB','screw',part,[round(5.62+7.62*(n-1),2),15.,18.2],n,7.62,21.9,3.3,
             detail='Use 8.3 mm insertion and 3.8 mm side offset for the trial. Verify the mating depth with the actual header.')
    plug('MS5','1757048','Phoenix Contact MSTB','screw','1757048',[25.4,15,18.3],5,5.08,21.9,3.1,
         more=['mscurrent'],detail='Use a trial side offset of 3.8 mm. Keep the two winding pins separate from the three bank connections.')
    plug('PC2','1149095','Phoenix Contact PC 16 HC','screw','1149095',[21.52,28.95,50.5],2,10.16,None,7.2,
         detail='Check the insertion direction and the exact J1109 header first. Do not infer the lead exit from the body axes.')
    def terminal(code,name,role,doc,page,dim,note):
        ours.append(d(code,places(name),name,role,'crimp',doc,dim,note+' The spring, retention tab and crimp wings show the approximate form before crimping. Verify the wire range, die and pull force separately.',
             page=page,basis='Terminal study',datum='Nose of contact',mpn=name))
    terminal('SXH','SXH-001T-P0.6','JST XH contact','XHP-3',2,[1.95,2.4,6.5],'Use shape B.')
    terminal('SPH','SPH-002T-P0.5S','JST PH contact','PHR-3',2,[1.5,2.08,5.7],'Use the standard insertion force option.')
    terminal('SEH','SEH-001T-P0.6','JST EH contact','EHR-2',1,[1.6,2.,5.7],'Check the open barrel at the rear.')
    terminal('SVH','SVH-41T-P1.1','JST VH contact','VHR-2N',2,[3.,3.8,10.6],'Check the wire section and crimp support.')
    terminal('KKC','08-50-0032','Molex KK contact','kkpin',3,[1.98,2.45,10.414],'Use the 0.41 inch reference length. Check the barrel profile of the actual loose contact.')
    terminal('MFC','430300008','Molex Micro-Fit contact','micpin',1,[1.85,2.51,11.],'Use the 11 mm reference. Confirm the maximum wing spread after forming.')
    assert len(ours)==23
    return ours
