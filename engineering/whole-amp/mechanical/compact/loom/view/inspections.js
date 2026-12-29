'use strict';
// Show only the part and cable named by each inspection. Read gaps from the model.
window.inspections=function inspections(data){
 const {wires,points}=data;
 const value=k=>wires[k].gap.toFixed(4)+' mm';
 const [first,second,d,center]=data.close[0];
 return {
   speaker:{key:'monitorA',label:'Speaker',body:'Speaker',aim:points.speaker,
      note:'The speaker check leaves '+value('monitorA')+' after the movement and placement allowances. Check cable restraint here.'},
   pilot:{key:'pilotB',label:'AC pilot',body:'S51',aim:points.pilot,
      note:'AC pilot lead at S51. The body check leaves '+value('pilotB')+'. Verify heat and insulation.'},
   baffle:{key:'outA',label:'Wrap at V5',body:'Baffle',aim:points.baffle,
      note:'The baffle check leaves '+points.wrap_mm.toFixed(4)+' mm beyond the wrap. Check the 7 mm interval.'},
   closest:{key:first,other:second,label:'Closest pair',aim:center,
      note:first+' and '+second+' have '+d.toFixed(4)+' mm left between their movement limits.'},
   heater:{key:'heater12',other:'heater34',label:'Heater links',
      note:'The 12.6 V heater links run from V2 to V1 and from V3 to V4. Verify lug position and clearance.'},
   feed:{key:'t05drv',label:'J2 feed',aim:wires.t05drv.tails[0][1][0],
      note:'Check J2.1 for RAW and J2.2 for GND. Keep J1102 pin 3 off the pair.'},
   dc:{key:'DC1',other:'DC2',label:'DC support',
      note:'Keep both 24 V leads on one support. Allowing separate movement fails the fit check.'}
 };
};
