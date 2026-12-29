/* Compare two measured filter legs with the saved small-signal model. */
((root)=>{
  'use strict';
  const abs=z=>Math.hypot(...z), mul=([a,b],[c,d])=>[a*c-b*d,a*d+b*c];
  const add=([a,b],[c,d])=>[a+c,b+d], sub=([a,b],[c,d])=>[a-c,b-d];
  const scale=([x,y],a)=>[x*a,y*a];
  const range=[[5.2,7.8],[5.2,7.8],[612,748],[612,748]];
  function response({hz,Y_S:y,R_ohm:R},[lp,ln,cp,cn]){
    const w=2*Math.PI*hz;
    const p=[R,w*lp*1e-6], n=[R,w*ln*1e-6];
    const a=add([1,0],mul(p,[0,w*cp*1e-9]));
    const b=add([1,0],mul(n,[0,w*cn*1e-9]));
    const sum=add(a,b);
    const det=add(mul(a,b),mul(y,add(mul(a,n),mul(b,p))));
    const d=abs(sum)/(2*abs(det));
    const common=abs(add(sub(b,a),scale(mul(y,sub(n,p)),2)))/(2*abs(sum));
    return {d,common};
  }
  function estimate(terms,legs,cal){
    if(legs.length!==4 || !legs.every((v,i)=>Number.isFinite(v)&&v>=range[i][0]&&v<=range[i][1]))return null;
    if(terms.length!==18)throw Error('Incomplete filter inputs');
    const rows=terms.map(q=>{
      const ratio=response(q.cold,legs).d/response(q.cold,q.ref).d;
      const hot=response(q.hot,legs);
      const V=q.base*hot.d/response(q.hot,q.ref).d/(cal?ratio:1);
      const margin=Math.min(V-q.limits[0],q.limits[1]-V);
      if(!Number.isFinite(margin)||!Number.isFinite(hot.common))throw Error('Invalid voltage');
      return {key:q.id,V,margin,common:hot.common,ratio};
    });
    return {rows,levels:rows.map(r=>r.V),low:Math.min(...rows.map(r=>r.V)),high:Math.max(...rows.map(r=>r.V)),
      guard:Math.min(...rows.map(r=>r.margin)),common:Math.max(...rows.map(r=>r.common)),
      misses:rows.filter(r=>r.margin<0).length};
  }
  root.estimatePairs=estimate;
})(globalThis);
