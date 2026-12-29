/* Read only the board and heat records for this layout. Values are in board coordinates. */
(() => {
'use strict';
const info=window.ThermalG,pcb=window.GBoard;
const W=216,H=128,N=W*H;
if (info.board!==pcb.hash || info.pitch!==.5 || pcb.layerNames.length!==8)
    throw Error('T05-G board and heat records differ.');
const channels=new Map();
function decode([scale,b64]) {
    const bytes=Uint8Array.from(atob(b64),c=>c.charCodeAt(0));
    if(bytes.length!==2*N)throw Error('Invalid grid length');
    const data=new DataView(bytes.buffer);
    return Float64Array.from({length:N},(_,i)=>{
        const q=data.getInt16(i*2,true);
        return q===-32768?NaN:q*scale;
    });
}
function fields(mode,z) {
    const key=mode+'-'+z;
    if(!channels.has(key)){
        const layer=info.modes[mode].grids[z];
        channels.set(key,Object.fromEntries(Object.entries(layer).map(([k,v])=>[k,v?decode(v):null])));
    }
    return channels.get(key);
}
function copper(net) {
    const row=info.foil[net];
    const values=new Float64Array(N*8);
    const layers=new Float64Array(8);
    let peak=0,at=0;
    row.index.forEach((k,n)=>{
        const val=row.microwatts[n];
        values[k]=val;
        layers[Math.floor(k/N)]+=val;
        if(val>peak){peak=val;at=k;}
    });
    return {values,peak,at,layers};
}
const nets=Object.keys(info.foil).sort((a,b)=>info.foil[b].watts-info.foil[a].watts);
const refs=Object.keys(info.modes.open.lands).sort((a,b)=>a.localeCompare(b,'en',{numeric:true}));
function center(i){return [(i%W+.5)/2,(Math.floor((i%N)/W)+.5)/2];}
function index(x,y){return x<0||y<0||x>=108||y>=64?-1:Math.floor(2*y)*W+Math.floor(2*x);}
function visible(r,z) {
    const q=pcb.parts[r];
    return z===(q.pose[3]==='B'?7:0)||q.pads.some(p=>p[6]);
}
function hit(x,y,z){
    const candidates=refs.filter(r=>{
        const [a,b,c,d]=pcb.parts[r].area;
        return x>=a&&x<=c&&y>=b&&y<=d&&visible(r,z);
    });
    const area=r=>{const [a,b,c,d]=pcb.parts[r].area;return (c-a)*(d-b);};
    return candidates.sort((r,s)=>area(r)-area(s))[0];
}
function nearestFinite(land,g){
    const [a,b,c,d]=pcb.parts[land].area;
    const i=index((a+c)/2,(b+d)/2);
    if(i>=0&&Number.isFinite(g.t[i]))return i;
    let nearest=Infinity,at=-1;
    for(let k=0;k<N;k++){
        const [x,y]=center(k);
        const d2=(2*x-a-c)**2+(2*y-b-d)**2;
        if(d2<nearest&&Number.isFinite(g.t[k])){nearest=d2;at=k;}
    }
    return at;
}
window.GHeat={info,pcb,W,H,N,fields,nets,refs,center,index,visible,hit,copper,nearestFinite};
})();
