/* Temperatures are rises in K until the final step. Positive lead flow heats the board. */
((root)=>{
  'use strict';
  function branches(x,esr,share,lead,factors,rule){
    const [[t0,b],[c,t1]]=x.theta;
    const a=t0+lead[0],d=t1+lead[1];
    const [g,h]=factors.map(n=>n*x.G_W_K);
    if(![a,d,g,h,esr,...lead,share,1-share].every(v=>Number.isFinite(v)&&v>0))throw Error('Invalid heat input');
    if(!['rated_test_current','parallel_resistance'].includes(rule))throw Error('Unknown leakage model');
    const current=[x.total_A*share,x.total_A*(1-share)];
    const leak=rule==='rated_test_current'?[x.reference_W,x.reference_W]:x.leak_W;
    const ripple=current.map(i=>esr*i*i);
    const heat=ripple.map((w,i)=>w+leak[i]);
    const det=(1+a*g)*(1+d*h)-b*c*g*h;
    const X=x.empty_K[0]+a*heat[0]+b*heat[1];
    const Y=x.empty_K[1]+c*heat[0]+d*heat[1];
    const rise=[((1+d*h)*X-b*h*Y)/det,((1+a*g)*Y-c*g*X)/det];
    const pad=rise.map((t,i)=>heat[i]-factors[i]*x.G_W_K*t);
    return rise.map((v,i)=>{
      const land=x.empty_K[i]+x.theta[i][0]*pad[0]+x.theta[i][1]*pad[1];
      const air=v*factors[i]*x.G_W_K;
      if(!(Math.abs(land+pad[i]*lead[i]-v)<1e-8 && Math.abs(pad[i]+air-heat[i])<1e-10))
        throw Error('Heat does not balance');
      return {case_C:x.air_C+v,pad_C:x.air_C+land,current_A:current[i],air_W:air,
              lead_W:pad[i],heat_W:heat[i],leak_W:leak[i],ripple_W:ripple[i]};
    });
  }
  root.canBranches=branches;
})(typeof window==='undefined'?module.exports:window);
