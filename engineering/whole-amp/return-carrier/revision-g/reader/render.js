/* Read-only rendering of the KiCad plan and native zone contours. */
(() => {
'use strict';
const {b,planes,shape,refs,visible,camera} = window.GModel;
const colors=['#ed9563','#70d4ce','#8ad0ff','#b5a5f4','#f7c86b','#6fbbff','#72b4de','#fa9688'];
const hot='#fff1a6';
function disk(c,x,y,r,col) {
    c.beginPath(); c.arc(x,y,r,0,Math.PI*2); c.fillStyle=col; c.fill();
}
function frame(c,q,r,state) {
    const [x,y,u,v]=q.area;
    const w=u-x,h=v-y,selected=r===state.ref;
    c.lineWidth=selected ? .16:.07;
    c.strokeStyle=selected?'#fff8ce':'#a7c2d6';
    c.fillStyle=selected?'#addbff27':'#0a213a8a';
    c.beginPath(); c.roundRect(x,y,w,h,.15); c.fill(); c.stroke();
    if(selected||state.labels) {
        const tilted=Math.abs(h)>Math.abs(w)*1.12;
        const size=Math.min(1.22,(tilted?w:h)*.53,(tilted?h:w)*1.21/r.length);
        if(!selected&&size<.62&&!state.zoom)return;
        c.save(); c.translate((x+u)/2,(y+v)/2);
        if(state.back)c.scale(-1,1);
        if(tilted)c.rotate(-Math.PI/2);
        c.textAlign='center'; c.textBaseline='middle';
        c.font='bold '+size+'px system-ui';
        c.lineWidth=.17; c.strokeStyle='#071b30'; c.strokeText(r,0,0);
        c.fillStyle=selected?'#fffadb':'#e5f1ff'; c.fillText(r,0,0); c.restore();
    }
}
function trace(c,[net,z,w,p,q],focus) {
    c.beginPath();
    c.strokeStyle=focus?hot:colors[z];
    c.lineWidth=w;
    c.moveTo(...p); c.lineTo(...q); c.stroke();
}
function draw(el,state) {
    const W=el.width,H=el.height,c=el.getContext('2d');
    const {z,net,back}=state;
    const view=camera(state.ref,state.zoom,back,W,H);
    c.setTransform(1,0,0,1,0,0);
    c.fillStyle='#081528'; c.fillRect(0,0,W,H);
    c.setTransform(view.sx,0,0,view.scale,view.tx,view.ty);
    c.lineWidth=.11;
    c.fillStyle='#102943'; c.fill(shape);
    c.strokeStyle='#97b8cf'; c.stroke(shape);
    c.lineJoin='round'; c.lineCap='round';
    for(const plane of planes) {
        if(z!==plane.z&&!(z===-1&&plane.net===net))continue;
        c.fillStyle=colors[plane.z]; c.globalAlpha=net&&net!==plane.net ? .22:.63;
        c.fill(plane.path,'evenodd');
    }
    const active=t=>z===-1||t[1]===z;
    c.globalAlpha=net ? .18:(z===-1 ? .56:.84);
    for(const t of b.tracks) if(active(t)&&t[0]!==net)trace(c,t,false);
    c.globalAlpha=1;
    if(net) for(const t of b.tracks) if(active(t)&&t[0]===net)trace(c,t,true);
    for(const [signal,x,y,d,h] of b.vias) {
        disk(c,x,y,d/2,net===signal?hot:(net?'#42617c':'#98b6cd'));
        disk(c,x,y,h/2,'#03111e');
    }
    for(const r of refs) {
        const q=b.parts[r];
        if(!visible(q,z))continue;
        for(const [n,x,y,w,h,radius,drill]of q.pads) {
            const active=net&&q.pins[n]===net;
            if(n) {
                c.fillStyle=active?hot:(net&&r!==state.ref?'#6d8594':'#e9b283');
                c.beginPath(); c.roundRect(x-w/2,y-h/2,w,h,radius); c.fill();
            }
            if(drill)disk(c,x,y,drill/2,'#020f1d');
        }
    }
    for(const r of refs) {
        const q=b.parts[r];
        if(!visible(q,z)||r===state.ref)continue;
        if(state.labels&&(z===-1||z===0||z===7)&&
           (z!==-1||visible(q,back?7:0)))frame(c,q,r,state);
    }
    if(visible(b.parts[state.ref],z))frame(c,b.parts[state.ref],state.ref,state);
    return view;
}
window.GRender=draw;
})();
