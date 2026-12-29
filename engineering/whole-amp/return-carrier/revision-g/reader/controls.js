(() => {
'use strict';
const {b,refs,names,visible,hit,endpoints}=window.GModel;
const id=k=>document.getElementById(k), plot=id('foil');
let transform=null;
const state={ref:'U5',net:'RAW',z:0,back:false,zoom:false,labels:true};
for(const r of refs)id('ref').add(new Option(r,r));
for(const n of names)id('net').add(new Option(n,n));
b.layerNames.forEach((n,i)=>id('layer').add(new Option(n,i)));
function button(text,task){
    const el=document.createElement('button');
    el.type='button'; el.textContent=text;
    el.addEventListener('click',task);
    return el;
}
function render() {
    transform=window.GRender(plot,state);
    const {ref:r,net:n,z}=state,q=b.parts[r];
    const [x,y,angle,side='F']=q.pose;
    id('ref').value=r; id('net').value=n; id('layer').value=z;
    id('back').checked=state.back; id('zoom').checked=state.zoom; id('labels').checked=state.labels;
    id('spec').textContent=[r,q.name,q.part,q.code].filter(Boolean).join('  ·  ');
    id('location').textContent=(side==='B'?'Rear':'Front')+'  ·  X '+x+' mm  ·  Y '+y+' mm  ·  '+angle+'°  ·  '+q.type+(q.silk?'':'  ·  Assembly reference only');
    const hidden=!visible(q,z);
    const tracks=b.tracks.filter(t=>(z===-1||t[1]===z)&&(!n||t[0]===n));
    const vias=b.vias.filter(t=>!n||t[0]===n);
    const lens=tracks.reduce((sum,[,,,a,d])=>sum+Math.hypot(d[0]-a[0],d[1]-a[1]),0);
    const field=b.planes.filter(t=>(z===-1||b.layerNames[z]===t[1])&&(!n||n===t[0]));
    id('length').textContent=(n||'All signals')+'  ·  '+tracks.length+' segments  ·  '+lens.toFixed(2)+' mm  ·  '+vias.length+' through vias  ·  '+field.length+' filled areas';
    id('facing').textContent=(state.back?'Rear view, mirrored':'Front view')+'  ·  '+(z===-1?'All layers':b.layerNames[z])+(hidden?'  ·  '+r+' is on another layer':'');
    id('pinBar').replaceChildren();
    for(const [num,name] of Object.entries(q.pins)){
        const el=button(num+'  '+(name||'Open'),()=>{state.net=name;state.z=-1;render()});
        el.disabled=!name;
        el.setAttribute('aria-pressed',String(Boolean(n&&name===n)));
        id('pinBar').append(el);
    }
    const nodes=n?endpoints(n):[];
    id('network').textContent=n?n+' connects '+nodes.length+' pin functions.':'Select a pin to follow its net.';
    id('nodes').replaceChildren(...nodes.map(node=>button(node,()=>select(node.split('.')[0],true))));
}
function select(r,keepNet=false){
    if(!b.parts[r])return;
    state.ref=r;
    const q=b.parts[r];
    if(!keepNet)state.net='';
    state.back=q.pose[3]==='B';
    state.z=keepNet?-1:(state.back?7:0);
    render();
}
id('ref').onchange=e=>select(e.target.value);
id('net').onchange=e=>{state.net=e.target.value;state.z=-1;state.zoom=false;render()};
id('layer').onchange=e=>{state.z=Number(e.target.value);if([0,7].includes(state.z))state.back=state.z===7;render()};
for(const key of ['back','zoom','labels'])id(key).onchange=e=>{state[key]=e.target.checked;render()};
id('resetBoard').onclick=()=>{Object.assign(state,{ref:'U5',net:'RAW',z:0,back:false,zoom:false,labels:true});render()};
for(const p of document.querySelectorAll('[data-gref]'))p.onclick=()=>{
    state.zoom=p.dataset.full!=='1';state.labels=true;
    state.net=p.dataset.signal||'';select(p.dataset.gref,true);
};
plot.onclick=e=>{
    const a=plot.getBoundingClientRect(),v=transform;
    const r=hit(((e.clientX-a.left)*plot.width/a.width-v.tx)/v.sx,
        ((e.clientY-a.top)*plot.height/a.height-v.ty)/v.scale,state.z===-1?(state.back?7:0):state.z);
    if(r)select(r);
};
id('revision').textContent=b.revision+'  ·  '+b.hash.slice(0,12);
render();
})();
