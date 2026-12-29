/* Evaluate a loose, unpowered transformer record. No device or storage access. */
(function (root) {
  "use strict";
  function value(x) {
    if (typeof x !== "number" && typeof x !== "string") return NaN;
    if (!/^(?:\d+(?:\.\d*)?|\.\d+)$/.test(String(x).trim())) return NaN;
    const n=Number(x);
    return Number.isFinite(n) && n>0 ? n : NaN;
  }
  function band(row,key) {
    const x=value(row[key]), u=value(row[key+"U"]);
    if (!(u>0 && x>u && Number.isFinite(x+u))) return null;
    return {x,u,lo:x-u,hi:x+u};
  }
  function inside(r,a,b) {
    const gap=8*Number.EPSILON*Math.max(r.hi,b);
    return r.lo>=a-gap && r.hi<=b+gap;
  }
  function text(r) { return typeof r==="string" && r.trim().length>0; }
  function evaluate(r) {
    const out={step:"resistance",end:"",valid:false,release:false};
    function stop(message) { return {...out,message}; }
    if (!r || r.loose!==true || !text(r.sample) || !text(r.meter))
      return stop("Identify the loose sample, terminal B, meter and range. Disconnect all sources and loads.");
    const p=band(r,"p1"), q=band(r,"p2");
    if (!p || !q) return stop("Enter both resistances and their positive error limits.");
    const gap=8*Number.EPSILON*Math.max(p.hi,q.hi);
    const end=p.hi+gap<q.lo ? "P1" : q.hi+gap<p.lo ? "P2" : "";
    if (!end) return stop("Hold. The winding intervals touch or overlap. Leave both ends unselected.");
    out.end=end;
    out.step="load";
    if (r.end!==end) return stop("Record "+end+" as the lower resistance end. Check the terminal mark.");
    const load=band(r,"load");
    const allowed={parallel:[49.5,50.5],single:[49.8501,49.9499]};
    if (!load || !Object.hasOwn(allowed,r.kind) || !inside(load,...allowed[r.kind]))
      return stop("Check the resistance of the separate load. Include meter error before connecting it.");
    if (!text(r.cap) || r.fitted!==true) return stop("Identify the 2.7 nF part and confirm the parallel load.");
    out.step="instrument";
    if (r.ground!==true || r.pair!==true || !text(r.probes))
      return stop("Hold. Verify both instrument returns at 0 and the two matched probes. Leave B free of ground clips.");
    if (!["CH1","CH2"].includes(r.channel) || !["High Z","50 ohms","Other"].includes(r.display) || !text(r.reference))
      return stop("Record the generator channel, display load, scale and reference check.");
    out.step="waveforms";
    const a=band(r,"a"), b=band(r,"b"), y=band(r,"y");
    if (!a || !b || !y || r.differential!==true || r.steady!==true)
      return stop("Record the input, the RMS of the difference waveform and the repeat input. Check the traces.");
    const before=1000*y.x/a.x, after=1000*y.x/b.x;
    const lo=1000*y.lo/Math.max(a.hi,b.hi);
    const hi=1000*y.hi/Math.min(a.lo,b.lo);
    if (![before,after,lo,hi,b.x-a.x].every(Number.isFinite) || !(lo>0 && hi>=lo))
      return stop("Hold. Check the units and error limits.");
    out.ratios=[before,after];
    out.drift_mV=b.x-a.x;
    if (Math.abs(b.x-a.x)>a.u+b.u+1e-10) return stop("Hold. The input change exceeds the combined reading limits.");
    if ([a,b].some(v=>Math.abs(v.x-100)>v.u+1e-10))
      return stop("Hold. Both measured input intervals must contain 100 mV RMS.");
    return {...out,step:"reading",valid:true,range:[lo,hi],
      message:"Loaded reading interval only. Probe loading, drift between readings and phase remain separate."};
  }
  const api={evaluate};
  if (typeof module!=="undefined" && module.exports) module.exports=api;
  else root.looseRecord=api;
})(globalThis);
