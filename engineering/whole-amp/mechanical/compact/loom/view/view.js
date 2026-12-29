'use strict';
(function(){
 const get=id=>document.getElementById(id);
 const data=window.loomScene;
 const {wires}=data, keys=Object.keys(wires);
 const styles=[
   ['AC line','#b3344b','line'],['High voltage','#8746ad','ht hv tube'],
   ['Audio','#127174','quiet tone grid'],['Control','#386db7','logic'],
   ['Power','#35486a','power bond'],['Heater','#a05531','heater'],
   ['Speaker','#267dae','speaker'],['Fixed','#4d5765','fixed']
 ];
 function style(w){return styles.find(a=>a[2].split(' ').includes(w.group))}
 const meshes=window.loomMeshes(data,window.renegadeModel,w=>style(w)[1]);
 const canvas=get('weave'), render=window.fitRenderer(canvas,meshes);
 const inspection=window.inspections(data);
 let stop='';
 const choices=get('wire'), selectPair=get('pair');
 const pairs=[...data.close.slice(-2),...data.close.slice(0,-2)];
 const digits=(x,n=2)=>Number(x).toFixed(n);
 const mm=(x,n=2)=>digits(x,n)+' mm';
 const describe=k=>wires[k]?k+' · '+wires[k].ends.join(' ↔ '):k.replace(/^case\//,'');
 function node(parent,tag,text=''){
    const el=document.createElement(tag); el.textContent=text;
    parent.append(el);return el;
 }
 for(const [label,color] of [['Selected','#ff9238'],...styles,['Band','#dba438']]){
    const entry=node(get('legend'),'span');
    node(entry,'i').style.background=color;node(entry,'span',label);
 }
 for(const group of styles){
    const opt=node(choices,'optgroup');opt.label=group[0];
    for(const k of keys.filter(k=>style(wires[k])===group))opt.append(new Option(describe(k),k));
 }
 for(const [i,[a,b,d]]of pairs.entries()){
    const flag=['AC · ','Audio · '][i]||'';
    selectPair.add(new Option(flag+a+' / '+b+' · '+mm(d,3),String(i)));
 }
 let key='t05drv',mode='all',index=0;
 function visible(){
    const list=new Set([key]);
    if(mode==='inspect'){
      const other=inspection[stop].other;
      if(other)list.add(other);
    }else if(mode==='pair'){
      list.add(pairs[index][0]);list.add(pairs[index][1]);
    }else if(mode==='all'||mode==='group'){
      for(const k of keys)if(mode==='all'||style(wires[k])===style(wires[key]))list.add(k);
    }else if(mode==='near'){
      for(const [a,b]of pairs)if(a===key||b===key){list.add(a);list.add(b)}
      if(key==='DC1'||key==='DC2'){list.add('DC1');list.add('DC2')}
    }
    return list;
 }
 function show(){
   const list=visible(),groups=new Set(list);
   if(get('clips').checked)for(const k of list)groups.add('band/'+k);
   for(const g of meshes.groups){
      const source=g==='case/Speaker'||g==='case/Baffle'?'speaker':'gear';
      if(get(source).checked){
        const body=inspection[stop]?.body;
        if(mode!=='inspect'||!body||g==='case/'+body)groups.add(g);
      }
   }
   get('shown').textContent=[mode==='inspect'?inspection[stop].label:mode==='pair'?'Pair':mode==='near'?'Nearby':mode==='group'?style(wires[key])[0]:mode==='one'?'Solo':'All',
     list.size+' of '+keys.length+' paths',key].join('   /   ');
   return {groups,highlight:key};
 }
 const camera=window.orbitControl(canvas,render,show,select,describe);
 function describeWire(){
    const block=get('details');block.replaceChildren();
    const w=wires[key];
    node(block,'small',style(w)[0].toUpperCase());
    node(block,'h2',key);
    node(block,'p',w.ends.join(' ↔ '));
    const table=node(block,'dl');
    function row(label,value){
       const d=node(table,'div');node(d,'dt',label);node(d,'dd',value);
    }
    row('Path only',mm(w.mm,1));
    row('Jacket diameter',mm(w.od,2));
    if(w.bend){
       row('Bend / minimum',digits(w.bend[0])+' / '+mm(w.bend[1]));
       row('Leads / bands',w.leads+' / '+w.bands.length);
       row('Body before bands',w.near+' · '+mm(w.gap,3));
    }else node(block,'p',key.startsWith('DC')?'Keep both 24 V wires on one support.':'Use the cabinet report for the fixed bend check.');
    if(w.tails){
       for(const [,,pad,net]of w.tails)node(block,'p',pad+' — '+net);
    }
    if(key==='t05drv')node(block,'p','Leave J1102 pin 3 off this pair.');
 }
 function change(){
    choices.value=key; selectPair.value=String(index);
    if(mode!=='inspect')stop='';
    const info=get('inspect-note');
    info.hidden=!stop;
    info.textContent=stop?inspection[stop].note:'';
    for(const b of document.querySelectorAll('[data-stop]'))b.setAttribute('aria-pressed',String(stop===b.dataset.stop));
    for(const b of document.querySelectorAll('[data-mode]'))b.setAttribute('aria-pressed',String(b.dataset.mode===mode));
    const [a,b,d]=pairs[index];
    const target=index<2?'5 mm target.':'Check the jacket spacing.';
    get('result').textContent=a+' / '+b+' · '+mm(d,4)+' after movement. '+target;
    describeWire();camera.refresh();
 }
 function select(k){
    if(!Object.hasOwn(wires,k))return;
    if(mode==='inspect'){
      get('gear').checked=false;get('speaker').checked=false;mode='one';
    }
    key=k;
    if(mode==='pair'&&!pairs[index].slice(0,2).includes(k))mode='one';
    if(mode!=='pair'){
      const n=pairs.findIndex(([a,b])=>a===k||b===k);
      if(n>=0)index=n;
    }
    change();
 }
 function fit(){camera.fit([...visible()].map(k=>wires[k]))}
 function pair(near){
    if(mode==='inspect'){get('gear').checked=false;get('speaker').checked=false;}
    index=Number(selectPair.value);
    const [a,b,,point]=pairs[index];mode='pair';
    if(key!==a&&key!==b)key=a;
    change();
    if(near)camera.locate(point,9);else fit();
 }
 choices.onchange=()=>{select(choices.value);camera.fit([wires[key]])};
 selectPair.onchange=()=>pair(false);
 get('local').onclick=()=>pair(true); get('both').onclick=()=>pair(false);
 get('center').onclick=()=>{if(mode==='pair'||mode==='inspect')fit();else camera.fit([wires[key]])};
 for(const id of ['gear','speaker','clips'])get(id).onchange=camera.refresh;
 for(const b of document.querySelectorAll('[data-mode]'))b.onclick=()=>{
   if(mode==='inspect'){get('gear').checked=false;get('speaker').checked=false;}
   mode=b.dataset.mode;change();
   if(mode==='all')camera.view('angle',true);else fit();
 };
 function reset(){
    for(const id of ['gear','speaker','pan','clips'])get(id).checked=id==='clips';
    index=0;key='t05drv';mode='all';change();camera.view('angle',true);
 }
 get('reset').onclick=reset;
 function visit(id){
    const point=inspection[id];
    stop=id;key=point.key;mode='inspect';
    get('pan').checked=false;get('clips').checked=true;
    get('gear').checked=point.body==='S51';
    get('speaker').checked=point.body==='Speaker'||point.body==='Baffle';
    index=Math.max(0,pairs.findIndex(([a,b])=>a===key||b===key));
    change();
    camera.view(['pilot','speaker','heater','baffle'].includes(id)?'top':'angle',true);
    if(point.aim)camera.locate(point.aim,id==='feed'?11:7);else fit();
 }
 for(const [id,item] of Object.entries(inspection)){
    const b=node(get('stops'),'button',item.label);
    b.dataset.stop=id;b.onclick=()=>visit(id);
 }
 const start=new URLSearchParams(location.search).get('at');
 if(Object.hasOwn(inspection,start))visit(start);else reset();
})();
