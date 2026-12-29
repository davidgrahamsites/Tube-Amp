/* Shared board inspection controls. Keep the loss and temperature reporting in their own adapter. */
'use strict';
window.B1reader=function(plugin){
  const ui=id=>document.getElementById(id),boards=window.B1_ATLAS.boards;
  const S={tag:'power',board:boards.power,net:'',ref:'',layer:-1,labels:true,zones:true,traces:true};
  const clean=t=>String(t??'').replace(/[<>&"']/g,ch=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&#39;'})[ch]);
  const val=(x,n=2)=>Number(x).toFixed(n);
  function quantity(w){
    if(w===null||w===undefined)return 'Open';
    if(!w)return '0 W';
    if(w<1e-6)return val(w*1e9,1)+' nW';
    if(w<.001)return val(w*1e6,2)+' µW';
    if(w<1)return val(w*1e3,2)+' mW';
    return val(w,3)+' W'
  }
  function badge(attr,v,text){return '<button type="button" class="chip" data-'+attr+'="'+clean(v)+'">'+clean(text||v)+'</button>'}
  function link(href,text){return '<a href="'+clean(href)+'">'+clean(text)+'</a>'}
  function locate(x,y,hit){
    const extra=plugin?.point?.(S,x,y)||'';
    ui('coords').textContent=[hit.key,hit.num?'pin '+hit.num:'',hit.n,extra,val(x,1)+' × '+val(y,1)+' mm'].filter(Boolean).join(' · ')
  }
  function navigate(hit){
    if(hit.key)choose(hit.key,'');
    else if(hit.n)choose('',hit.n);
    else choose('','')
  }
  const map=B1surface(ui('circuit'),navigate,locate);
  const tools={ui,boards,S,map,clean,val,quantity,badge,link,draw,choose,switchTo};
  function choose(ref,net,center=false){
    const b=S.board;
    if((ref&&!b.parts[ref])||(net&&!b.nets[net]))return;
    S.ref=ref;S.net=net;
    ui('find').value=ref||net||'';
    ui('suggest').replaceChildren();
    if(center&&ref){
      const [x,y,u,v]=b.parts[ref].box;
      const r=Math.max(6,(u-x+v-y)/2.5);map.fit([x-r,y-r,u+r,v+r])
    }
    draw()
  }
  function switchTo(tag,ref='',net=''){
    if(!boards[tag])return;
    S.tag=tag;S.board=boards[tag];S.layer=-1;
    const b=S.board;
    ui('layer').innerHTML='<option value="-1">All layers</option>'+b.layers.map((l,i)=>
      '<option value="'+i+'">'+clean(l)+' · '+val(b.track_mm[i],0)+' mm</option>').join('');
    for(const btn of ui('board-switch').querySelectorAll('button'))btn.setAttribute('aria-pressed',String(btn.dataset.tag===tag));
    ui('facts').textContent=b.span.join(' × ')+' mm  ·  '+b.layers.length+' layers  ·  '+Object.keys(b.parts).length+' footprints  ·  '+Object.keys(b.nets).length+' nets';
    ui('circuit').setAttribute('aria-label',tag+' board. Use the part and net list to select a route. Press plus or minus to zoom. Use arrow keys to pan.');
    ui('coords').textContent='F.Cu view  ·  X right  ·  Y down';
    ui('all-parts').innerHTML=Object.keys(b.parts).map(k=>badge('ref',k)).join('');
    ui('all-nets').innerHTML=Object.keys(b.nets).sort().map(k=>badge('net',k)).join('');
    map.set(S);map.fit();choose(b.parts[ref]?ref:'',b.nets[net]?net:'')
  }
  function pins(v){
    let entries=new Map();
    for(let [num,n,x,y] of v.pads){
      if(!num||entries.has(num))continue;
      const mate=v.plug?.positions?.find(z=>Number(z.number)===Number(num));
      entries.set(num,[n,mate?.far])
    }
    return Array.from(entries.entries()).sort((a,b)=>Number(a[0])-Number(b[0])).map(([num,[n,far]])=>
      '<div class="pin"><b>'+clean(num)+'</b><div>'+(n?badge('net',n):'Open')+(far?'<small>'+clean(far)+'</small>':'')+'</div></div>').join('')
  }
  function position(ref){
    let v=S.board.parts[ref],header=v.plug;
    let [x,y,angle]=v.origin;
    let q='<small>'+clean(v.sheet||v.category)+'</small><h3>'+clean(ref)+' &nbsp; '+clean(v.value)+'</h3>';
    q+=plugin?.detail?.(S,ref)||'';
    q+='<p>Origin '+val(x)+', '+val(y)+' mm · '+val(angle,0)+'°</p>';
    q+='<div class="partcode">'+clean(v.part||v.package)+'</div>';
    if(header)q+='<p>'+clean(header.role)+'<br>Mate '+clean(header.mate)+(header.terminal?' · '+clean(header.terminal):'')+'</p>';
    q+='<div class="row">'+badge('focus',ref,'Zoom to '+ref)+(v.domestic?link(v.domestic,'China listing'):v.search?link(v.search,'China search'):'')+'</div>';
    if(header)q+='<p>'+link('parts.html?plug='+encodeURIComponent(ref)+'#wires','Compare plug pins')+'</p>';
    if(v.part)q+='<p>'+link('parts.html?q='+encodeURIComponent(v.part)+'#catalogue','Check the parts list')+'</p>';
    if(v.review)q+='<p>'+clean(v.review)+'</p>';
    if(ref==='J1109')q+='<p class="warn">Check the side entry, body, wire bend, and withdrawal path before selecting this pair.</p>';
    q+='<p class="package">'+clean(v.package)+'</p>';
    if(header?.same_family_peers?.length)q+='<details><summary>Same family · check keying</summary>'+header.same_family_peers.map(k=>badge('jump',k)).join('')+'</details>';
    return q+pins(v)
  }
  function route(net){
    let v=S.board.nets[net],html='<small>'+(v.assigned?'Allocated copper test':'Test current only')+'</small><h3>'+clean(net)+'</h3>';
    html+=plugin?.route?.(S,net)||'';
    for(let m of v.probes){
      html+='<div class="probe"><strong>'+val(m.r,3)+' mΩ</strong> · '+quantity(m.W)+' at '+(+m.amp)+' A';
      if(v.budget!=null)html+='<br>Budget '+clean(v.budget)+' mΩ · '+v.paths+' pairs';
      html+='<br>'+clean(m.start)+' → '+clean(m.end)+'<br>Hole walls '+quantity(m.wall_W)+'<br>Cell width '+val(m.step,3)+' mm</div>'
    }
    html+='<p>Use this current to compare paths. The loads can differ in service.</p>';
    html+='<div class="row">'+v.pins.map(k=>badge('ref',k.split('.')[0],k)).join('')+'</div>';
    return html
  }
  function summary(){
    let b=S.board;
    let path='cad/'+S.tag+'/'+b.name;
    return (plugin?.summary?.(S)||'')+'<small>Saved KiCad project</small><h3>'+clean(b.name)+'</h3>'+
      '<p>'+b.tracks.length+' track segments · '+b.vias.length+' vias<br>'+b.pages+' schematic pages<br>'+b.run+' routed connections</p>'+
      '<div class="row">'+[['.kicad_pro','Project'],['.kicad_pcb','Board'],['.kicad_sch','Schematic']].map(([ext,x])=>link(path+ext,x)).join(' ')+'</div>'+
      '<p>'+link('evidence/'+S.tag+'-audit.json','Open native check')+'</p>'+
      '<small>Board file · SHA-256</small><p class="package">'+clean(b.source)+'</p>'
  }
  function draw(){
    plugin?.prepare?.(S);
    ui('readout').innerHTML=S.ref?position(S.ref):S.net?route(S.net):summary();
    ui('readout').scrollTop=0;
    ui('selection').textContent=S.ref||S.net||'Board overview';
    ui('legend').textContent=S.layer===-1?'All copper layers · top view':S.board.layers[S.layer]+' · top view';
    map.request()
  }
  const find=ui('find');
  function matches(){
    let t=find.value.trim().toUpperCase(),hits=[];
    if(!t)return hits;
    let keys=[S.tag,...Object.keys(boards).filter(k=>k!==S.tag)];
    for(let tag of keys){
      let b=boards[tag];
      for(let [r,v] of Object.entries(b.parts)){
        let title=(r+' '+v.value+' '+v.part+' '+v.sheet).toUpperCase();
        if(title.includes(t))hits.push({tag,ref:r,score:r===t?0:r.startsWith(t)?1:3,label:r+' · '+(v.value||v.sheet)})
      }
      for(let n of Object.keys(b.nets)){
        if(n.toUpperCase().includes(t))hits.push({tag,net:n,score:n===t?0:2,label:n})
      }
    }
    return hits.sort((a,b)=>a.score-b.score).slice(0,18)
  }
  let found=[];
  function show(){
    found=matches();
    ui('suggest').innerHTML=found.map((q,i)=>badge('match',String(i),q.tag+'  /  '+q.label)).join('')||
              (find.value.trim()?'<p>No match</p>':'')
  }
  function focusOn(q){
    if(!q)return;
    if(q.tag!==S.tag)switchTo(q.tag);
    choose(q.ref||'',q.net||'',!!q.ref)
  }
  find.addEventListener('input',show);
  find.addEventListener('keydown',e=>{
    if(e.key==='Enter')focusOn(matches()[0]);
    else if(e.key==='Escape'){find.value='';show();choose('','')}
  });
  ui('inspection').addEventListener('click',e=>{
    let btn=e.target.closest('button');if(!btn)return;
    let m=btn.dataset;
    if(m.tag)switchTo(m.tag);
    if(m.ref)choose(m.ref,'');
    if(m.net)choose('',m.net);
    if(m.match)focusOn(found[Number(m.match)]);
    if(m.jump)focusOn({tag:Object.keys(boards).find(k=>boards[k].parts[m.jump]),ref:m.jump});
    if(m.focus)choose(m.focus,'',true);
    if(m.scale)map.zoom(Number(m.scale));
    if(m.action==='fit')map.fit();
    if(m.action==='clear'){choose('','');map.fit()}
  });
  for(let key of ['zones','traces','labels']){
    ui(key).checked=S[key];
    ui(key).addEventListener('change',e=>{S[key]=e.target.checked;map.request()})
  }
  ui('layer').addEventListener('change',e=>{S.layer=Number(e.target.value);draw()});
  plugin?.install?.(tools);
  let a=new URLSearchParams(location.search),tag=a.get('board')||'power';
  switchTo(boards[tag]?tag:'power',a.get('part')||'',a.get('net')||'');
  return tools
};
