/* Coordinates stay in KiCad component view. Convert only at the drawing boundary. */
(() => {
'use strict';
const b = window.GBoard;
const refs = Object.keys(b.parts).sort((a,z) => a.localeCompare(z,'en',{numeric:true}));
const names = [...new Set(Object.values(b.parts).flatMap(q=>Object.values(q.pins)).filter(Boolean))].sort();
const shape = new Path2D('M2 0H106L108 2V62L106 64H2L0 62V2Z');
const planes = b.planes.map(([net,z,v]) => {
    const path = new Path2D();
    for(let i=0;i<v.length;i+=2) {
        if (i===0) path.moveTo(v[i]/1000,v[i+1]/1000);
        else path.lineTo(v[i]/1000,v[i+1]/1000);
    }
    path.closePath();
    return {net,z:b.layerNames.indexOf(z),path};
});
function visible(q,z) {
    return z===-1 || (q.pose[3]==='B'?7:0)===z || q.pads.some(p=>p[6]);
}
function camera(ref,close,back,W,H) {
    const [x,y,u,v] = b.parts[ref].area;
    const span=close?Math.max(24,u-x+12,(v-y+10)*W/H):111;
    const scale=Math.min(W/span,H/(close?span*H/W:67));
    const center=(v,n,h)=>Math.max(h,Math.min(n-h,v));
    const cx=close?center((u+x)/2,108,W/scale/2):54;
    const cy=close?center((v+y)/2,64,H/scale/2):32;
    const sx=back?-scale:scale;
    return {sx,scale,tx:W/2-cx*sx,ty:H/2-cy*scale};
}
function hit(x,y,z){
    const candidates=refs.filter(key=>{
        const q=b.parts[key];
        const [a,c,d,e]=q.area;
        return visible(q,z)&&x>a-.15&&x<d+.15&&y>c-.15&&y<e+.15;
    });
    return candidates[0];
}
function endpoints(net) {
    return refs.flatMap(r=>Object.entries(b.parts[r].pins).filter(([,n])=>n===net).map(([k])=>r+'.'+k));
}
window.GModel={b,planes,shape,refs,names,visible,camera,hit,endpoints};
})();
