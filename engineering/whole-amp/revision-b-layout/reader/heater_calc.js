/* Low-line warm comparison. Use milliohms in the lead pair and ohms in the source. */
function heaterEstimate(data, length, area, surface, temperature, joints) {
  if (![length, area, temperature, joints].every(Number.isFinite) || length < 0 || length > 2 ||
      temperature < 20 || temperature > 105 || joints < 0 || joints > 30 ||
      !['plain','coated'].includes(surface) || ![1.5,2.5].includes(area)) return null;
  const perMeter=data.r20[surface][area]*(1+data.alpha*(temperature-20));
  const copper=2*length*perMeter;
  const path=copper+joints;
  const c=data.low;
  const amps=c.volts/(c.fixed+c.load+path/1000);
  return {copper,path,spare:data.limit-path,voltage:c.load*amps,margin:(c.load*amps-c.floor)*1000,
          loss:amps*amps*path/1000,amps,limitLength:Math.max(0,(data.limit-joints)/(2*perMeter)),
          available:joints<=data.limit};
}
if (typeof module!=='undefined') module.exports=heaterEstimate;
