/* Plot sampled heat-flow vectors in plan view. Keep the scale fixed across layers. */
(() => {
'use strict';
const {pcb,refs,visible,W,H,N,center}=window.GHeat;
const colors=[[12,32,64],[15,101,155],[52,193,206],[245,233,207],[255,140,70],[193,47,64]];
function color(x){
    const f=Math.max(0,Math.min(1,x))*(colors.length-1);
    const a=Math.min(colors.length-2,Math.floor(f));
    return colors[a].map((v,i)=>Math.round(v+(colors[a+1][i]-v)*(f-a)));
}
const stamp=document.createElement('canvas');
stamp.width=W;stamp.height=H;
const buf=stamp.getContext('2d');
function arrow(c,x,y,px,py){
    const a=Math.hypot(px,py);
    if(a<.015)return;
    const l=Math.min(3.05,.5+Math.log1p(a/.15)*.56);
    c.save();c.translate(x,y);c.rotate(Math.atan2(py,px));
    c.beginPath();c.moveTo(-l/2,0);c.lineTo(l/2,0);
    c.moveTo(l/2-.34,-.23);c.lineTo(l/2,0);c.lineTo(l/2-.34,.23);
    c.strokeStyle='rgba(255,255,255,.72)';c.lineWidth=.23;c.stroke();
    c.strokeStyle='#081c3a';c.lineWidth=.11;c.stroke();c.restore();
}
function draw(target,state) {
    const {z,g,rc,viz,range,ref,net,parts,vectors,mark}=state;
    const loss=viz==='loss';
    const q=buf.createImageData(W,H);
    const [lo,hi]=range;
    for(let i=0;i<N;i++){
        if(!Number.isFinite(g.t[i]))continue;
        const f=loss?Math.sqrt(rc.values[z*N+i]/rc.peak):(g.t[i]-lo)/(hi-lo);
        q.data.set([...color(f),255],i*4);
    }
    buf.putImageData(q,0,0);
    const c=target.getContext('2d');
    c.setTransform(target.width/108,0,0,target.height/64,0,0);
    c.fillStyle='#081525';c.fillRect(0,0,108,64);
    c.imageSmoothingEnabled=false;c.drawImage(stamp,0,0,108,64);
    c.lineJoin='round';c.lineCap='round';
    if(vectors&&!loss){
        for(let y=4;y<H;y+=9)for(let x=4;x<W;x+=9){
            const i=y*W+x;
            if(Number.isFinite(g.t[i]))arrow(c,...center(i),g.x[i],g.y[i]);
        }
    }
    const labels=[];
    for (const r of refs){
        if(!visible(r,z))continue;
        const p=pcb.parts[r];
        const selected=loss?Object.values(p.pins).includes(net):r===ref;
        if(!selected&&!parts)continue;
        const [x,y,u,v]=p.area;
        c.beginPath();c.rect(x,y,u-x,v-y);
        c.strokeStyle=selected?'#061e34':'rgba(10,30,51,.5)';c.lineWidth=selected?.37:.055;c.stroke();
        if(selected){
            c.strokeStyle='#fcfbf0';c.lineWidth=.18;c.stroke();
            if(!loss||Object.keys(window.ThermalG.foil[net].amps).length<=7)
                labels.push([r,Math.max(2.1,Math.min(105,(x+u)/2)),Math.max(1.4,y-.55)]);
        }
    }
    c.font='bold 1.34px system-ui';c.textAlign='center';
    for(let args of labels){
        c.strokeStyle='#082138';c.lineWidth=.38;c.strokeText(...args);
        c.fillStyle='white';c.fillText(...args);
    }
    if(mark!==null){
        c.beginPath();c.arc(...center(mark),.84,0,2*Math.PI);
        c.lineWidth=.36;c.strokeStyle='#071629';c.stroke();c.lineWidth=.17;c.strokeStyle='white';c.stroke();
    }
}
window.GHeatDraw=draw;
})();
