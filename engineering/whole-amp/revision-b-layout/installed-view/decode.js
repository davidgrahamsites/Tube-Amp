/* Decode the checked 0.5 mm copper and temperature files without network access. */
window.AmpFields=(()=>{
  "use strict";
  async function expand(raw) {
    const block=Uint8Array.from(atob(raw),ch=>ch.charCodeAt(0));
    const stream=new Blob([block]).stream().pipeThrough(new DecompressionStream("deflate"));
    return new Response(stream).arrayBuffer();
  }
  const cache=new WeakMap();
  async function copper(rec,load,test) {
    const values=rec.cases[load], p=rec.probe;
    if(!test && values.A===null)return null;
    const pack=(!test && rec.port) || rec.sample;
    if(!cache.has(pack))cache.set(pack,expand(pack.raw));
    const buffer=await cache.get(pack);
    const {n,cols}=pack;
    if(buffer.byteLength!==4*n*(cols+1))throw Error("Unexpected tile count");
    const idx=new Uint32Array(buffer,0,n);
    const f=new Float32Array(buffer,4*n);
    const c=test?[p.calculation_A**2]:values.coeff;
    if(c.length!==cols)throw Error("Missing port weights");
    const q=new Float64Array(n);
    let peak=0,total=0;
    for(let j=0;j<cols;j++) {
      for(let i=0;i<n;i++)q[i]+=c[j]*f[j*n+i];
    }
    for(let i=0;i<n;i++){
      if(q[i]<-1e-10)throw Error("Negative loss");
      q[i]=Math.max(q[i],0);
      total+=q[i];
      peak=Math.max(peak,q[i]);
    }
    const goal=test?p.watts:values.W80;
    if(!Number.isFinite(total)||Math.abs(total-goal)>2.01e-6*goal+1.01e-12)throw Error("Copper balance failed");
    return {idx,q,peak,total,layers:test?rec.layers_W:values.layers_W};
  }
  async function heat(pack){
    const grid=new Uint16Array(await expand(pack.raw));
    if(grid.length!==pack.w*pack.h)throw Error("Field size mismatch");
    if(pack.delta){
      for(let i=0;i<grid.length;i++)if(i%pack.w)grid[i]+=grid[i-1];
    }
    let peak=0;
    for(const t of grid)if(t!==65535)peak=Math.max(peak,t);
    if(Math.abs(.01*peak-pack.peak)>.0051)throw Error("Field peak mismatch");
    return grid;
  }
  return {copper,heat};
})();
