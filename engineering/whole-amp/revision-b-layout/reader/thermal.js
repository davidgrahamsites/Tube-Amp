/* Keep probe, single-source and settled loads separate. The saved calculations stay read-only. */
'use strict';
window.boardReader=B1reader((()=>{
  const db=window.B1_HEAT,loss=window.B1_LOSS,C=window.B1colors,imp=db.influence;
  const params=new URLSearchParams(location.search);
  const keylist=Object.keys(imp.items).sort((a,b)=>a.localeCompare(b,'en',{numeric:true}));
  const labels={main:'Main',power:'Power and Control',reverb:'Reverb'};
  const basis={wave:'Waveform',equivalent:'Circuit equivalent',trial:'Trial value',bias:'DC bias',
    inactive:'Inactive in this case',open:'Loss still open',copper:'Included with copper',supply:'Supply calculation',
    fault:'Isolated fault',excluded:'Other heat excluded'};
  let ui,boards,S,map,clean,val,quantity,badge,link,draw,choose,switchTo,field,mode,source,currentTag='',selected='',active='',element='';
  const el=x=>ui(x).value;
  const temp=x=>val(x,1)+' °C',delta=x=>val(x,x<1?3:2)+' K';
  const pct=x=>val(100*x,1)+'%';
  function getLoad(){return db.profiles[el('heat-case')]}
  function offset(){return Number(el('heat-air'))-getLoad().air}
  function watts(){return Math.max(1,Math.min(1000,Number(el('heat-in'))||1))*.001}
  function amps(){return Math.max(.000001,Math.min(10,Number(el('probe-current'))||.000001))}
  function options(id,list){
    ui(id).replaceChildren(...list.map(([v,n])=>new Option(n,String(v))))
  }
  function setMode(name){ui('mode').value=name;draw()}
  function box(rows){
    return '<div class="readings">'+rows.map(([k,n])=>'<div><span>'+clean(k)+'</span><strong>'+clean(n)+'</strong></div>').join('')+'</div>'
  }
  function changeNet(){
    const q=loss.boards[S.tag][el('heat-path')];
    if(!q)return;
    selected=el('heat-path');
    ui('probe-current').value=q.amp;
    choose('',q.net)
  }
  function chooseSource(ref){
    if(!imp.items[ref])return;
    ui('heat-part').value=ref;
    ui('mode').value='single';
    const tag=imp.items[ref].tag;
    if(tag!==S.tag)switchTo(tag,ref);
    else choose(ref,'')
  }
  function install(t){
    B1budget.connect(t);
    B1circuits.connect(t);
    ({ui,boards,S,map,clean,val,quantity,badge,link,draw,choose,switchTo}=t);
    if(db.hardware_verified||db.release||loss.hardware_verified||loss.release)throw Error('Unexpected evidence status');
    for(let [k,b] of Object.entries(boards)){
      if(db.source[k]!==b.source||loss.source[k]!==b.source)throw Error('Saved board mismatch')
    }
    options('heat-case',Object.entries(db.profiles).map(([k,q])=>[k,q.title]));
    if(db.profiles[params.get('case')])ui('heat-case').value=params.get('case');
    options('heat-air',[25,30,35,40,45,50,55,60,65,70,75,80].map(x=>[x,x+' °C']));
    ui('heat-air').value='70';
    ui('heat-scale').value=params.get('scale')==='compare'?'compare':'local';
    options('heat-part',keylist.map(k=>[k,k+' · '+labels[imp.items[k].tag]+' · '+boards[imp.items[k].tag].parts[k].value]));
    ui('heat-part').value=imp.items[params.get('source')]?params.get('source'):'R22';
    if(['steady','single','plain','copper'].includes(params.get('mode')))ui('mode').value=params.get('mode');
    for(let id of ['heat-case','heat-air','heat-face','heat-scale','arrows'])ui(id).onchange=()=>draw();
    for(let k of ['heat-in','probe-current'])ui(k).onchange=()=>{
      let f=ui(k);f.value=Math.max(+f.min,Math.min(+f.max,+f.value||+f.min));draw()
    };
    ui('heat-path').onchange=changeNet;
    ui('heat-part').onchange=()=>chooseSource(el('heat-part'));
    ui('mode').onchange=()=>{
      if(el('mode')==='single'&&imp.items[S.ref])ui('heat-part').value=S.ref;
      if(el('mode')==='copper')currentTag='';
      draw()
    };
    ui('inspection').addEventListener('click',e=>{
      let data=e.target.closest('button')?.dataset;
      if(data?.inject)chooseSource(data.inject);
      if(data?.plot){
        ui('mode').value='copper';
        selected=data.plot;currentTag='';
        choose('',loss.boards[S.tag][data.plot].net)
      }
      if(data?.steady)setMode('steady')
    });
    ui('heat-peak').onclick=()=>{
      if(!field?.xy)return;
      const [x,y]=field.xy,r=mode==='single'?20:mode==='copper'?7:11;
      map.fit([x-r,y-r,x+r,y+r])
    }
  }
  function display(z,stats,note,risk,unit,format){
    field=z;S.overlay=z?.draw||null;
    ui('heat-peak').disabled=!z?.xy;
    ui('heat-stats').innerHTML=stats.map(([v,t])=>'<div><strong>'+clean(v)+'</strong><span>'+clean(t)+'</span></div>').join('');
    ui('heat-note').className=risk?'risk':'';
    ui('heat-note').textContent=note;
    const legend=ui('palette');legend.hidden=!z;
    if(z)legend.innerHTML='<div class="thermal-ticks"><span>'+clean(unit)+'</span><span>○ Peak</span></div><div class="ramp" style="background:'+z.ramp+'"></div><div class="thermal-ticks">'+z.ticks.map(n=>'<span>'+clean(format(n))+'</span>').join('')+'</div>';
    ui('coords').textContent=unit+'  ·  X right  ·  Y down'
  }
  function load(){
    const rec=getLoad(),tag=S.tag,side=el('heat-face'),shift=offset(),air=Number(el('heat-air'));
    const q=rec.maps[tag+'_'+side],sum=rec.totals[tag];
    const scope=el('heat-scale')==='compare'?Object.values(rec.maps):[q];
    const max=Math.max(...scope.map(a=>a.peak+shift));
    let high=rec.fault?Math.max(10,Math.ceil((max-air)/10)*10):el('heat-scale')==='compare'?Math.max(45,Math.ceil((max-air)/5)*5):Math.max(1,Math.ceil(max-air));
    let z=C.canvas(C.temperatures(q,rec.mm,1,shift),air,air+high);
    if(el('arrows')==='on')z=B1flow.decorate(z,rec.flow[tag]);
    if(rec.extraCopper&&tag==='main')z=B1flow.copper(z,rec.extraCopper);
    const trial=rec.stress?rec.stress+' ':rec.extraCopper?(rec.patchKind==='pair'?'R21 and R22 trial. ':'R22 trial only. ')+'The dashed blue outline marks the added copper on Main. The saved board has the original copper. ':'';
    const note=rec.fault?'Failure to interrupt. Other loads are off. High results are outside this model’s useful range. Do not treat the peak as a part rating or a safe operating point.':
      trial+'Steady estimate at '+val(rec.mm,1)+' mm. Heat from tubes and external devices is separate. Open losses are omitted. '+(shift?'Shift all boundaries together. Hold electrical losses and cooling coefficients fixed. ':'')+
      (tag==='reverb'&&air>=70?'The U630 ambient limit is 70 °C. Check actual local air.':'Use the pad temperature for comparison only.');
    display(z,[[temp(q.peak+shift),'Peak on this face'],[temp(q.mean+shift),'Face average'],[quantity(sum.parts),'Parts on this board'],[quantity(sum.copper),'Modeled copper loss']],note,
      !!rec.fault||!!rec.stress||!!rec.extraCopper||air>70||(tag==='reverb'&&air>=70),'Outer foil · '+(side==='back'?'back through the board':'front')+' · °C',n=>val(n,1))
  }
  function one(){
    source=el('heat-part');
    const q=imp.items[source],r=q.maps[S.tag],w=watts();
    const a=C.temperatures(r,imp.patch,w,0);
    const max=el('heat-scale')==='compare'?Math.max(...Object.values(q.maps).map(x=>x.peak))*w:r.peak*w;
    const z=C.canvas(a,0,Math.max(.000001,max),30);
    display(z,[[source,labels[q.tag]+' · '+q.at],[quantity(w),'Heat added at source'],[delta(w*r.peak),'Peak on this board'],[delta(w*q.self),'Source pads · mean rise']],
      'One heat source only. Each square shows the largest front foil rise in an 8 mm area. Switch boards to see heat transfer. Select a part and use “Set as heat source” to move the load.',false,
      'Rise above fixed air · K · nonlinear scale',n=>val(n,n>=.1?2:n>=.001?3:5))
  }
  function conductor(){
    const tag=S.tag,items=loss.boards[tag],m=Object.keys(items);
    const name=tag==='power'?'CTRL_AC1':tag==='main'?'B_PRE':'DRIVER';
    const picks=S.net?m.filter(k=>items[k].net===S.net):[];
    const refresh=currentTag!==tag;
    if(refresh){
      currentTag=tag;
      options('heat-path',m.map(k=>[k,k+' · '+items[k].start+' → '+items[k].end]))
    }
    const next=picks.length?(picks.includes(selected)?selected:picks[0]):refresh?m.find(k=>items[k].net===name)||m[0]:selected;
    if(refresh||next!==selected){
      selected=next;
      ui('heat-path').value=next;
      ui('probe-current').value=items[next].amp
    }
    const q=items[next],i=amps(),v=C.trace(q,S.board,S.layer,i);
    const z=v.peak?C.canvas(v,0,v.peak,100,true):null;
    let msg=(q.assigned?'Allocated path. ':'Sensitivity path. ')+q.start+' → '+q.end+'. The test current is independent of the operating load. The color scale adjusts to the selected layer. ';
    if(!z)msg+='No loss here. Select all layers. ';
    if(q.warning?.length)msg+='Review the grid warnings in the path record.';
    display(z,[[q.net,'Selected net'],[val(q.mohm,3)+' mΩ','Complete path at 80 °C'],
      [quantity(q.mohm*.001*i*i),'All layers'],[quantity(v.total),'Selected layers']],msg,false,
      'Joule heating · W per 0.5 mm square · nonlinear scale',quantity)
  }
  function prepare(){
    mode=el('mode');
    ui('thermal-balance').hidden=mode!=='steady';
    B1circuits.make(el('heat-case'),getLoad(),offset(),mode==='steady');
    if(mode==='steady')B1budget.make(el('heat-case'),getLoad(),S.tag,offset());
    const view={arrow:mode==='steady',case:mode==='steady',face:mode==='steady',air:mode==='steady',range:mode==='steady'||mode==='single',
        part:mode==='single',watts:mode==='single',path:mode==='copper',amp:mode==='copper'};
    for(let [k,show] of Object.entries(view))ui(k+'-group').hidden=!show;
    ui('zones').disabled=mode!=='plain';
    if(mode==='single')one();
    else if(mode==='copper')conductor();
    else if(mode==='steady')load();
    else display(null,[],'Copper layout. Select a heat study to view model results.',false,'Layout in mm')
  }
  function point(s,x,y){
    if(!field)return '';
    let v=field.point(x,y);
    if(v===null)return '';
    return mode==='single'?delta(v):mode==='copper'?quantity(v):temp(v)+(mode==='steady'&&el('arrows')==='on'?B1flow.hint(getLoad().flow[S.tag],x,y,quantity):'')
  }
  function src(ref){
    return '<div class="inline-group">'+badge('inject',ref,'Set as heat source')+'</div>'
  }
  function summary(){
    if(mode==='single'){
      let q=imp.items[source],w=watts();
      return '<small>One source · front foil</small><h3>'+clean(source)+' · '+quantity(w)+'</h3>'+
        box(Object.entries(q.maps).map(([k,v])=>[labels[k],delta(v.peak*w)]))+
        '<p>Nearby pads by mean rise</p>'+q.near.map(([ref,n])=>badge('jump',ref,ref+' · '+delta(w*n))).join('')+
        '<p>'+badge('steady','1','Return to steady heat')+'</p>'
    }
    if(mode==='copper'){
      let q=loss.boards[S.tag][selected];
      return '<small>One path · foil and hole walls</small><h3>'+clean(q.net)+'</h3>'+probe(selected)+
        '<div class="row">'+badge('net',q.net,'View route')+'</div>'
    }
    if(mode==='plain')return '';
    const r=getLoad(),sum=r.totals[S.tag];
    const refs=Object.keys(S.board.parts).filter(k=>r.parts[k]);
    refs.sort((a,b)=>r.parts[b].peak_C-r.parts[a].peak_C);
    let top=refs.slice(0,5);
    return '<small>Highest temperature at a pad</small><h3>'+clean(labels[S.tag])+'</h3>'+
      '<div class="row">'+top.map(k=>badge('ref',k,k+' · '+temp(r.parts[k].peak_C+offset()))).join('')+'</div>'+
      '<p>'+link(r.source,'Open calculation')+'</p>'+
      (S.tag==='power'?'<small>Estimated junction temperatures</small>'+box(Object.entries(r.junction).map(([k,x])=>[k,temp(x+offset())]))+
      '<small>Heat sinks</small>'+box(Object.entries(r.heatSink).map(([k,x])=>[k,temp(x+offset())])):'')+
      '<p class="tiny">'+(r.fault?'Only losses in the failed branch are included.':sum.open+' part losses remain open. The path totals include the copper tie.')+'</p>'
  }
  function detail(s,ref){
    if(!imp.items[ref])return '<p>Mounting point. Metal fastener and chassis conduction are open.</p>';
    const resp=imp.items[ref];
    if(mode==='single'){
      let w=watts(),q=imp.items[source],v=q.maps[S.tag];
      return '<div class="assigned"><strong>'+clean(source)+' at '+quantity(w)+'</strong><br>'+delta(v.peak*w)+' peak on this board</div>'+
        (q.device[ref]!==undefined?box([['Junction rise',delta(q.device[ref]*w)]]):'')+
        (ref===source?'<p>The source is at the '+clean(resp.at)+'. Mean rise at its pads is '+delta(w*resp.self)+'.</p>':src(ref))+
        '<p>'+badge('steady','1','Show operating estimate')+'</p>'
    }
    if(mode==='copper'){
      return '<p>Select a net at a pin below to move the path test. The heat map follows the selected path.</p>'+src(ref)
    }
    if(mode==='plain')return '';
    const row=getLoad(),q=row.parts[ref],d=offset();
    const values=[['Part loss',q.W===null?(q.type==='copper'?'In copper':q.type==='excluded'?'Excluded':'Open'):quantity(q.W)],
      ['Hottest pad cell',temp(q.peak_C+d)],['Pad mean',temp(q.mean_C+d)]];
    if(q.A!==null)values.push(['Current term',q.A>=.001?val(q.A*1000,2)+' mA':val(q.A*1e6,2)+' µA']);
    if(ref in row.junction)values.push(['Junction',temp(row.junction[ref]+d)]);
    if(q.body){
      values.push(['Estimated body',temp(q.body.body_C+d)]);
      q.body.pad_C.forEach((t,i)=>values.push(['Pin '+(i+1)+' mean',temp(t+d)]));
      q.body.to_pad_W.forEach((p,i)=>values.push(['To pin '+(i+1),(p<0?'−':'')+quantity(Math.abs(p))]))
    }
    let title=basis[q.type]||q.type;
    let html='<div class="assigned '+(q.W===null?'hold-loss':'')+'"><b>'+clean(title)+'</b>'+box(values)+clean(q.note)+'</div>';
    html+=B1circuits.incoming(el('heat-case'),ref,box);
    if(q.type==='open')html+='<p><a href="loss-tests.html#loss-'+clean(ref)+'">View the separate loss test for '+clean(ref)+'</a></p>';
    if(row.extraCopper&&(ref==='R22'||ref==='R21'&&row.patchKind==='pair')){
      const net=ref==='R22'?'DR_CF':'B_PRE';
      html+='<p>Additional '+net+' copper in this heat trial</p>'+box(Object.entries(row.extraCopper).map(([k,o])=>[k,val(o[ref.toLowerCase()+'_mm2']??o.additional_mm2,2)+' mm²']));
      html+='<p>Compare the same load with the separate lead model. Keep the current fixed.</p>'
    }
    if(ref==='U630')html+='<p>Check the local air at U630. The upper operating temperature is 70 °C. Pad and air temperatures differ.</p>';
    if(q.basis&&Object.keys(q.basis).length){
      html+='<details><summary>Model inputs</summary>'+box(Object.entries(q.basis).map(([k,v])=>[k,Array.isArray(v)?v.map(x=>typeof x==='number'?+x.toPrecision(5):x).join(', '):typeof v==='number'?+v.toPrecision(6):String(v)]))+'</details>'
    }
    html+=src(ref);
    return html+'<p class="tiny">A separate 100 mW at the '+clean(resp.at)+' gives '+delta(.1*resp.self)+' mean pad rise with the reference cooling.</p>'
  }
  function probe(key){
    const q=loss.boards[S.tag][key],i=amps();
    let text=box([['Path loss',quantity(q.mohm*.001*i*i)],['Hole wall share',pct(q.wall_W/(q.mohm*.001*q.amp**2))],['Solver grid',val(q.step,3)+' mm']]);
    const list=q.layers_ohm.map((r,j)=>[S.board.layers[j],r]).filter(a=>a[1]>0);
    return text+box(list.map(([k,v])=>[k,quantity(v*i*i)]))+
      (q.warning?.length?'<p class="tiny">'+clean(q.warning.join(' '))+'</p>':'')
  }
  function route(s,net){
    let html='';
    for(let k of Object.keys(loss.boards[S.tag]).filter(k=>loss.boards[S.tag][k].net===net)){
      const q=getLoad().traces[S.tag][k];
      if(mode==='steady')html+='<div class="assigned"><b>'+clean(k)+'</b><br>'+
        (q.W===null?'No operating loss assigned':quantity(q.W)+' · '+clean(q.method))+'</div>';
      if(mode==='copper'&&selected===k)html+='<div class="assigned"><b>Current path trial</b>'+probe(k)+'</div>';
      else html+=badge('plot',k,'Plot '+k)
    }
    return html+'<p class="source-label">The values below use the saved test current.</p>'
  }
  return {install,prepare,point,summary,detail,route}
})());
