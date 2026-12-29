/* Bind front-view probes and the selected operating point to the offline reader. */
(() => {
'use strict';
const {info,pcb,fields,refs,nets,center,index,copper,nearestFinite,hit,N}=window.GHeat;
const id=n=>document.getElementById(n);
const show=(k,s)=>{id(k).textContent=s;};
const fmt=(x,n=3)=>Number(x).toFixed(n);
const micro=x=>x===0?'0':x>=.01?fmt(x,3):x.toExponential(2);
const draw=window.GHeatDraw;
const layer=id('z'),screen=id('screen'),part=id('ref'),net=id('net'),face=id('mode'),view=id('viz');
let state=null;
const choices=(obj,arr)=>arr.forEach(([label,k])=>obj.add(new Option(label,k)));
choices(layer,pcb.layerNames.map((n,i)=>[n,i]));
choices(part,refs.map(r=>[r+' · '+pcb.parts[r].name,r]));
choices(net,nets.map(r=>[r+' · '+micro(info.foil[r].watts*1e6)+' µW',r]));
part.value='U2';net.value='OUTNL';
show('missing',info.missing.join('  ·  '));
show('hash',info.board.slice(0,12));
function probe(i) {
    const {z,g,rc}=state;
    const el='reading';
    if (i<0||i>=N||!Number.isFinite(g.t[i])){show(el,'Outside the modeled board.');return;}
    const [x,y]=center(i),r=hit(x,y,z);
    const units=(v)=>fmt(v,4)+' mW';
    const towards=g.z?'   ·   down '+units(g.z[i]):'   ·   rear face';
    show(el,(r?r+'   ·   ':'')+fmt(x,2)+', '+fmt(y,2)+' mm   ·   '+fmt(g.t[i],2)+' °C   ·   '+net.value+' '+micro(rc.values[N*z+i])+' µW'+
        '   ·   east '+units(g.x[i])+'   ·   south '+units(g.y[i])+towards);
}
function render(reason) {
    const r=part.value,q=pcb.parts[r],n=net.value,s=info.modes[face.value],v=info.foil[n];
    const rc=copper(n);
    if(reason==='select')layer.value=q.pose[3]==='B'?7:0;
    if(reason==='netpeak')layer.value=Math.floor(rc.at/N);
    const z=Number(layer.value),loss=view.value==='loss',g=fields(face.value,z);
    const hi=Math.max(...s.peaks.map(p=>p.peak_C));
    const lo=Math.min(...s.peaks.map((_,i)=>fields(face.value,i).t.reduce((a,b)=>Number.isFinite(b)?Math.min(a,b):a,Infinity)));
    const max=s.peaks[z];
    let mark=reason==='select'?nearestFinite(r,g):index(...max.xy_mm);
    if(loss)mark=rc.layers[z]>0?rc.values.subarray(z*N,(z+1)*N).reduce((a,b,i,ar)=>b>ar[a]?i:a,0):null;
    state={z,g,rc,viz:view.value,range:[lo,hi],ref:r,net:n,parts:id('outline').checked,vectors:id('arrows').checked,mark};
    id('arrows').disabled=loss;
    draw(screen,state);
    show('base',loss?'0 µW':fmt(lo,2)+' °C');
    show('top',loss?micro(rc.peak)+' µW':fmt(hi,2)+' °C');
    show('scale',loss?'Copper loss per cell · square root scale':'Board temperature · linear scale');
    show('locus',pcb.layerNames[z]+'   /   '+(loss?n:'Air '+s.air+' °C'));
    show('maximum',loss?micro(rc.layers[z])+' µW on this layer':fmt(max.peak_C,2)+' °C peak   ·   '+max.xy_mm.join(', ')+' mm');
    show('partSummary',r+'   ·   '+(q.pose[3]==='B'?'rear':'front')+'   ·   '+fmt(s.lands[r],2)+' °C on the hottest assigned pad   ·   '+
        (Object.hasOwn(info.parts,r)?micro(1e3*info.parts[r])+' mW applied':'No separate heat load assigned'));
    show('budget','Front '+fmt(s.sinks.front*1000)+' mW   ·   rear '+fmt(s.sinks.rear*1000)+' mW   ·   '+fmt(info.total*1000)+' mW total');
    const b=s.levels[z];
    show('thru',b?pcb.layerNames[z]+' to '+pcb.layerNames[z+1]+'   ·   '+fmt(b.down_W*1e3)+' mW down   ·   '+fmt(b.up_W*1e3)+' mW up   ·   '+fmt(b.net_W*1e3)+' mW net down':'The back copper is the last modeled layer.');
    show('netSummary',n+'   ·   '+micro(v.watts*1e6)+' µW on all layers, including '+micro(v.via*1e6)+' µW in plated holes.');
    id('ports').replaceChildren(...Object.entries(v.amps).sort((a,b)=>b[1]-a[1]).map(([k,a])=>{
        const row=document.createElement('tr');
        for(const s of [k,micro(a*1e3)]){const cell=document.createElement('td');cell.textContent=s;row.append(cell);}
        return row;
    }));
    show('portCount',n+'   ·   '+Object.keys(v.amps).length+' terminal groups');
    probe(mark??index(...max.xy_mm));
}
function cursor(e){
    const box=screen.getBoundingClientRect();
    return [(e.clientX-box.left)*108/box.width,(e.clientY-box.top)*64/box.height];
}
screen.addEventListener('pointermove',e=>probe(index(...cursor(e))));
screen.addEventListener('click',e=>{
    const [x,y]=cursor(e),k=hit(x,y,state.z);
    if(k){part.value=k;view.value='temp';render('clicked');}
    probe(index(x,y));
});
part.onchange=()=>{view.value='temp';render('select');};
id('locate').onclick=()=>{view.value='temp';render('select');};
net.onchange=id('copperPeak').onclick=()=>{view.value='loss';render('netpeak');};
view.onchange=()=>render(view.value==='loss'?'netpeak':'change');
for (const k of ['z','mode','outline','arrows'])id(k).onchange=()=>render('change');
render('initial');
})();
