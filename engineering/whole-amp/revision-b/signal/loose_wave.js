/* Read normalized, simultaneous scope samples. No instrument or storage access. */
(function (root) {
  "use strict";
  const hz=1000;
  const decimal=/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/;
  function number(x) {
    const y=x.trim();
    if (!decimal.test(y) || !Number.isFinite(Number(y))) throw Error("Use finite decimal seconds and volts on each row.");
    return Number(y);
  }
  function parse(source,mode) {
    if (!["input","pair","loaded"].includes(mode)) throw Error("Choose the connections for this file.");
    const lines=source.replace(/^\uFEFF/,"").replace(/\r\n/g,"\n").replace(/\n$/,"").split("\n");
    const name=mode==="input"?"time_s,ch1_V":"time_s,ch1_V,ch2_V";
    if (lines[0]!==name) throw Error("Use the header "+name+" and one row per sample.");
    const n=lines.length-1;
    if (n<3) throw Error("Include at least one whole cycle.");
    const t=new Float64Array(n), x=new Float64Array(n), y=new Float64Array(n);
    for (let j=0;j<n;j++) {
      const fields=lines[j+1].split(",");
      if (fields.length!==(mode==="input"?2:3)) throw Error("Check the column count on row "+(j+2)+".");
      t[j]=number(fields[0]);
      x[j]=number(fields[1]);
      if (mode!=="input") y[j]=number(fields[2]);
      if (j && t[j]<=t[j-1]) throw Error("Keep increasing time stamps. Do not merge separate captures.");
    }
    const dt=(t[n-1]-t[0])/(n-1);
    if (!Number.isFinite(dt) || dt<=0 || !Number.isFinite(1/dt)) throw Error("Check the time scale in seconds.");
    const periods=n*dt*hz, cycles=Math.round(periods);
    if (!Number.isSafeInteger(cycles) || cycles<1 || 2*cycles>=n)
      throw Error("Check the sample rate and duration for a 1 kHz signal.");
    if (Math.abs(periods-cycles)>.001*hz*dt) throw Error("Use whole 1 kHz cycles. Exclude the repeated endpoint.");
    for (let j=0;j<n;j++) {
      if (Math.abs((t[j]-t[0])/dt-j)>.001) throw Error("A time stamp is off the uniform sample grid.");
    }
    return {n,x,y,cycles,dt};
  }
  function analyze(source,mode) {
    const {n,x,y,cycles,dt}=parse(source,mode);
    const omega=2*Math.PI*cycles/n;
    let ss=0,s=0,a=0,b=0,xx=0,yy=0,lo=Infinity,hi=-Infinity;
    for (let k=0;k<n;k++) {
      const d=x[k]-y[k];
      ss+=d*d;
      s+=d;
      a+=d*Math.cos(omega*k);
      b+=d*Math.sin(omega*k);
      xx+=x[k]*x[k];
      yy+=y[k]*y[k];
      lo=Math.min(lo,d);
      hi=Math.max(hi,d);
    }
    const mean=s/n, rms=Math.sqrt(ss/n), c=2*a/n, q=2*b/n;
    let ac=0,rest=0;
    for (let k=0;k<n;k++) {
      const u=x[k]-y[k]-mean;
      ac+=u*u;
      rest+=(u-c*Math.cos(omega*k)-q*Math.sin(omega*k))**2;
    }
    const data={rate_Hz:1/dt,duration_s:n*dt,cycles,samples:n,
      ch1_rms_V:Math.sqrt(xx/n),rms_V:rms,mean_V:mean,ac_rms_V:Math.sqrt(ac/n),
      fundamental_rms_V:Math.hypot(c,q)/Math.SQRT2,other_rms_V:Math.sqrt(rest/n),
      minimum_V:lo,maximum_V:hi};
    if (mode!=="input") data.ch2_rms_V=Math.sqrt(yy/n);
    if (!Object.values(data).every(Number.isFinite)) throw Error("Reject this numeric range.");
    return {mode,...data,hardware_verified:false,release:false};
  }
  function preview(source,mode) {
    const {n,x,y,cycles,dt}=parse(source,mode);
    const limit=Math.min(n,Math.ceil(2/(dt*hz)));
    const stride=Math.ceil(limit/1400);
    const points=[];
    for (let k=0;k<limit;k+=stride) points.push([k*dt*1000,x[k],y[k],x[k]-y[k]]);
    return {points,stride,ms:Math.min(2,cycles)};
  }
  const api={analyze,preview};
  if (typeof module!=="undefined" && module.exports) module.exports=api;
  else root.looseWave=api;
})(globalThis);
